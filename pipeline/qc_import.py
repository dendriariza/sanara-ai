"""Import a reviewed QC workbook (Datapoints Methodology layout) into the database.

  export DATABASE_URL=...
  python3 -I pipeline/qc_import.py qc_reviewed/QC_ADRO_run_xxx_20261106.xlsx [--dry-run]

Per row, by Review Status:
  Approved  -> observation from the AI's pass-1 values; Result / Page No. / Excerpt must be unchanged
               (Disclosure Status, Green-specific, Confidence and Standard Ref may be changed)
  Corrected -> observation from the reviewer's Result / Page No. / Excerpt; Reason Code required
  Rejected  -> no observation; Reason Code required
  Deferred  -> recorded, nothing promoted
  blank     -> left pending
Approved/Corrected rows need Disclosure Status quantitative / qualitative / partial (a missing datapoint is a Reject).
Rows already decided in an earlier import are skipped (reported), so a re-exported workbook can be re-uploaded safely.
Promotion supersedes only the same (ticker, datapoint, year, document, page) — point-in-time, never overwritten.
"""
import argparse, os, sys
from openpyxl import load_workbook
sys.path.insert(0, os.path.dirname(__file__))
from common import db, parse_number, recording_scale  # noqa: E402

REVIEW = {"approved": "approved", "corrected": "corrected", "rejected": "rejected", "deferred": "deferred"}
STATUS = {
    "disclosed – quantitative": "disclosed_quantitative", "disclosed - quantitative": "disclosed_quantitative",
    "disclosed – qualitative": "disclosed_qualitative", "disclosed - qualitative": "disclosed_qualitative",
    "partially disclosed": "partially_disclosed", "not disclosed": "not_disclosed", "not applicable": "not_applicable",
}
PROMOTABLE = {"disclosed_quantitative", "disclosed_qualitative", "partially_disclosed"}
GAP_STATUS = {"not_disclosed", "not_applicable"}


def s(v): return "" if v is None else str(v).strip()


def same_number(a, b):
    if a is None or b is None: return a is None and b is None
    return abs(float(a) - float(b)) <= 1e-9 * max(1.0, abs(float(b)))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("file"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--rollback", action="store_true", help="do every write, check constraints, then roll back (nothing saved)"); a = ap.parse_args()
    wb = load_workbook(a.file, data_only=True); ws = wb["QC"]
    hdr = [s(c.value) for c in ws[1]]; H = {h: i for i, h in enumerate(hdr)}
    need = ["pair_id", "Result", "Disclosure Status", "Green-specific? (Y/N)", "Page No.", "Excerpt / Quote",
            "Standard Ref. Found in Report", "Confidence", "Reviewed By", "Review Status", "Reason Code", "Notes"]
    missing = [h for h in need if h not in H]
    if missing: sys.exit(f"not a Datapoints-layout QC workbook, missing columns: {missing}")
    g = lambda r, h: r[H[h]]
    rows = [r for r in ws.iter_rows(min_row=2, values_only=True) if r and g(r, "pair_id")]
    decided = [r for r in rows if s(g(r, "Review Status"))]
    print(f"{len(rows)} rows, {len(decided)} with a Review Status")
    problems, skipped = [], 0
    done = {k: 0 for k in REVIEW.values()}
    with db() as conn, conn.cursor() as cur:
        cur.execute("select code from qc_reason_codes"); codes = {x[0] for x in cur.fetchall()}
        for r in decided:
            pid8 = s(g(r, "pair_id"))
            dec = REVIEW.get(s(g(r, "Review Status")).lower())
            reviewer, reason, note = s(g(r, "Reviewed By")), s(g(r, "Reason Code")), s(g(r, "Notes")) or None
            status = STATUS.get(s(g(r, "Disclosure Status")).lower())
            green = s(g(r, "Green-specific? (Y/N)")).upper() == "Y"
            conf = s(g(r, "Confidence")).capitalize() or None
            stdref = s(g(r, "Standard Ref. Found in Report")) or None
            res, pg, quote = g(r, "Result"), g(r, "Page No."), s(g(r, "Excerpt / Quote"))
            if not dec: problems.append((pid8, f"Review Status {g(r, 'Review Status')!r} not one of Approved/Corrected/Rejected/Deferred")); continue
            if not reviewer: problems.append((pid8, "Reviewed By empty")); continue
            if dec in ("corrected", "rejected") and reason not in codes: problems.append((pid8, "Reason Code required")); continue
            if conf and conf not in ("High", "Medium", "Low"): problems.append((pid8, f"Confidence {conf!r}")); continue
            cur.execute("""select e.extraction_id, e.ticker, e.indicator_id, e.period_fy, e.doc_id, e.page, e.value_num, e.value_text,
                                  e.value_bool, e.value_normalised, e.unit_normalised, e.unit_as_printed, i.unit_default, e.quote,
                                  e.gate_quote, e.run_id, i.value_type, x.taxonomy_version, x.model_extract, e.qc_status, e.source_kind
                           from extractions e join indicators i using (indicator_id) join extraction_runs x using (run_id)
                           where e.pair_id::text like %s || '%%' order by e.pass_no""", (pid8,))
            passes = cur.fetchall()
            if not passes: problems.append((pid8, "pair not found")); continue
            if passes[0][19] != "pending": skipped += 1; continue
            (eid, ticker, iid, fy, doc_id, page, vnum, vtext, vbool, vnorm, unorm, uprint, udef, aiquote, gq, run_id,
             vtype, taxv, model, _, kind) = passes[0]
            scale = recording_scale(udef or "") if vtype == "numeric" else 1.0
            gap_row = kind in ("gap", "manual")
            if dec == "approved" and gap_row and status in GAP_STATUS:
                pass                                   # confirming the absence: a finding, promoted with null value
            elif dec in ("approved", "corrected") and status not in PROMOTABLE:
                problems.append((pid8, f"Disclosure Status {g(r, 'Disclosure Status')!r} cannot be {dec} on a row with a value; Reject with not_disclosed")); continue

            # what the reviewer's Result means for this datapoint type
            if vtype == "numeric":
                rnum = res if isinstance(res, (int, float)) else parse_number(res)
                if s(res) and rnum is None: problems.append((pid8, f"Result {res!r} is not a number")); continue
                if rnum is not None: rnum = float(rnum) * scale          # workbook shows the recording unit; DB stores canonical
                ai_num = vnorm if vnorm is not None else vnum
                value_changed = not same_number(rnum, ai_num)
            elif vtype == "boolean":
                rb = {"Y": True, "N": False}.get(s(res).upper())
                if s(res) and rb is None: problems.append((pid8, f"Result {res!r} must be Y or N")); continue
                value_changed = rb != vbool
            else:
                value_changed = s(res) != s(vtext)
            try: rpage = int(pg) if s(pg) else page
            except ValueError: problems.append((pid8, f"Page No. {pg!r}")); continue
            changed = value_changed or rpage != page or (quote and quote != s(aiquote))
            if gap_row and dec == "corrected":
                has_value = (vtype == "numeric" and rnum is not None) or (vtype == "boolean" and rb is not None) or (vtype not in ("numeric", "boolean") and s(res))
                if not has_value: problems.append((pid8, "Corrected on a not-found row needs a Result")); continue
                if status not in PROMOTABLE: problems.append((pid8, "Corrected row needs a Disclosed… status")); continue
                changed = True
            if gap_row and dec == "approved" and status in PROMOTABLE:
                problems.append((pid8, "a not-found row with a value must be Corrected, not Approved")); continue
            if dec == "approved" and changed and not gap_row:
                problems.append((pid8, "Result / Page No. / Excerpt changed — set Review Status to Corrected and add a Reason Code")); continue
            if dec == "corrected" and not changed and not gap_row:
                problems.append((pid8, "Corrected but Result / Page No. / Excerpt unchanged — use Approved")); continue

            if a.dry_run: done[dec] += 1; continue
            cur.execute("""update extractions set qc_status=%s, qc_by=%s, qc_at=now(), qc_reason_code=%s, qc_note=%s,
                             qc_disclosure_status=%s, qc_green_specific=%s, qc_confidence_label=%s, qc_standard_ref=%s,
                             qc_corrected_num=%s, qc_corrected_text=%s, qc_corrected_bool=%s, qc_corrected_page=%s, qc_corrected_quote=%s
                           where pair_id::text like %s || '%%'""",
                        (dec, reviewer, reason or None, note, status, green, conf, stdref,
                         rnum if dec == "corrected" and vtype == "numeric" else None,
                         s(res) if dec == "corrected" and vtype in ("text", "categorical") else None,
                         rb if dec == "corrected" and vtype == "boolean" else None,
                         rpage if dec == "corrected" and rpage != page else None,
                         quote if dec == "corrected" and quote != s(aiquote) else None, pid8))
            if dec == "approved" and gap_row:
                cur.execute("""select obs_id from observations where ticker=%s and indicator_id=%s and period_fy=%s and superseded_by is null and is_sample=false""",
                            (ticker, iid, fy))
                prev = [x[0] for x in cur.fetchall()]
                cur.execute("""insert into observations (ticker, indicator_id, period_fy, doc_id, page, quote, quote_verified, extraction_method,
                                 extraction_run_id, source_org, extraction_id, taxonomy_version, scope_note, disclosure_status, green_specific,
                                 confidence_label, standard_ref)
                               values (%s,%s,%s,%s,0,%s,true,%s,%s,'SANARA',%s,%s,%s,%s,%s,%s,%s) returning obs_id""",
                            (ticker, iid, fy, doc_id, "[not found in the document — confirmed by reviewer]" if kind == "gap" else "[external source — not available]",
                             "llm" if kind == "gap" else "manual", run_id, eid, taxv, f"QC gap confirmed by {reviewer}" + (f": {note}" if note else ""),
                             status, green, conf, stdref))
                new_id = cur.fetchone()[0]
                for o in prev: cur.execute("update observations set superseded_by=%s, supersede_reason='correction' where obs_id=%s", (new_id, o))
                cur.execute("update extractions set promoted_obs_id=%s where extraction_id=%s", (new_id, eid))
            elif dec in ("approved", "corrected"):
                if vtype == "numeric":
                    o_num, o_text, o_bool = (rnum if dec == "corrected" else (vnorm if vnorm is not None else vnum)), None, None
                    unit = unorm or udef or uprint
                elif vtype == "boolean":
                    o_num, o_text, o_bool, unit = None, None, (rb if dec == "corrected" else vbool), None
                else:
                    o_num, o_text, o_bool, unit = None, (s(res) if dec == "corrected" else vtext), None, None
                o_quote = quote or (aiquote if (gq or kind == "rule") else "") or ("[manual entry by reviewer — see Notes]" if gap_row else "[quote pending — corrected by QC, see extraction]")
                cur.execute("""select obs_id from observations where ticker=%s and indicator_id=%s and period_fy=%s and doc_id=%s
                               and page=%s and superseded_by is null and is_sample=false""", (ticker, iid, fy, doc_id, rpage))
                prev = [x[0] for x in cur.fetchall()]
                cur.execute("""insert into observations (ticker, indicator_id, period_fy, value_num, value_text, value_bool, unit, doc_id, page,
                                 quote, quote_verified, extraction_method, extraction_model, extraction_run_id, source_org, extraction_id,
                                 taxonomy_version, scope_note, disclosure_status, green_specific, confidence_label, standard_ref)
                               values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,true,%s,%s,%s,'SANARA',%s,%s,%s,%s,%s,%s,%s) returning obs_id""",
                            (ticker, iid, fy, o_num, o_text, o_bool, unit, doc_id, rpage, o_quote,
                             "rule" if kind == "rule" else ("manual" if gap_row else "llm"), model, run_id, eid, taxv,
                             f"QC {dec} by {reviewer}" + (f": {note}" if note else ""), status, green, conf, stdref))
                new_id = cur.fetchone()[0]
                for o in prev:
                    cur.execute("update observations set superseded_by=%s, supersede_reason='correction' where obs_id=%s", (new_id, o))
                # a value found later (e.g. on the official website) retires the confirmed gap for the same datapoint/year
                cur.execute("""update observations set superseded_by=%s, supersede_reason='better_source'
                               where ticker=%s and indicator_id=%s and period_fy=%s and superseded_by is null and obs_id<>%s
                                 and disclosure_status in ('not_disclosed','not_applicable')""", (new_id, ticker, iid, fy, new_id))
                cur.execute("update extractions set promoted_obs_id=%s where extraction_id=%s", (new_id, eid))
                cur.execute("select sector_idx from issuers where ticker=%s", (ticker,)); sec = (cur.fetchone() or [None])[0]
                if kind == "page" and not o_quote.startswith("["):
                  vrepr = f"{o_num:g} {unit or ''}".strip() if o_num is not None else (o_text or ("Y" if o_bool else "N"))
                  cur.execute("""insert into examples (indicator_id, extraction_id, ticker, sector_idx, period_fy, quote, value_repr, page, approved_by)
                               values (%s,%s,%s,%s,%s,%s,%s,%s,%s)""", (iid, eid, ticker, sec, fy, o_quote, vrepr, rpage, reviewer))
                cur.execute("update issuers set coverage_status='covered', coverage_since=coalesce(coverage_since, current_date) where ticker=%s", (ticker,))
            # a machine-read row published before review gives way to the reviewer's decision, whatever it was
            if dec != "deferred":
                cur.execute("""update observations set review_state='withdrawn'
                               where ticker=%s and indicator_id=%s and period_fy=%s and review_state='unreviewed'""", (ticker, iid, fy))
            done[dec] += 1
        if a.rollback:
            cur.execute("select count(*) from observations where extraction_id in (select extraction_id from extractions where qc_by=%s)", ("dryrun",))
            print("rollback test: observations that would be written =", cur.fetchone()[0])
            conn.rollback(); print("rolled back — nothing saved")
        elif not a.dry_run: conn.commit()
    print("applied:", done, f"· already decided, skipped: {skipped}")
    if problems:
        print(f"{len(problems)} rows NOT imported — fix and re-upload:", file=sys.stderr)
        for pid8, why in problems: print(f"  {pid8}: {why}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
