"""Import a reviewed QC workbook: write decisions to `extractions`, promote approvals/corrections to `observations`,
add approved rows to the `examples` bank.

  export DATABASE_URL=...
  python3 -I pipeline/qc_import.py qc/QC_ADRO_run_xxx_20261103.xlsx [--dry-run]

Validation (row skipped and reported, others proceed):
  * DECISION in approve/correct/reject/defer
  * reject and correct require REASON_CODE (and correct requires corrected_value for numeric indicators)
  * reviewer non-empty
Promotion rules:
  * approve  -> observation from pass 1 values (pass 2 is the check, not the source); quote_verified=true
  * correct  -> observation from corrected_* values; the quote stays the model's quote only if gate_quote passed, else blank + flagged
  * reject/defer -> no observation
  * promoting the same (ticker, indicator, fy, doc, page) twice supersedes the earlier observation (point-in-time rule);
    rows from different pages coexist and are resolved by a reviewer rejecting one (reason 'duplicate')
"""
import argparse, os, sys, datetime as dt
from openpyxl import load_workbook
sys.path.insert(0, os.path.dirname(__file__))
from common import db, parse_number  # noqa: E402

DECISIONS = {"approve", "correct", "reject", "defer"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("file"); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    wb = load_workbook(a.file, data_only=True); ws = wb["QC"]
    hdr = [c.value for c in ws[1]]; H = {h: i for i, h in enumerate(hdr)}
    rows = [r for r in ws.iter_rows(min_row=2, values_only=True) if r and r[H["pair_id"]]]
    decided = [r for r in rows if (r[H["DECISION"]] or "").strip()]
    print(f"{len(rows)} rows, {len(decided)} decided")
    problems, done = [], {"approve": 0, "correct": 0, "reject": 0, "defer": 0}
    with db() as conn, conn.cursor() as cur:
        cur.execute("select code from qc_reason_codes"); codes = {r[0] for r in cur.fetchall()}
        for r in decided:
            pid8, dec = r[H["pair_id"]], (r[H["DECISION"]] or "").strip().lower()
            reason, reviewer, note = (r[H["REASON_CODE"]] or "").strip(), (r[H["reviewer"]] or "").strip(), r[H["note"]]
            cv, cu, cp = r[H["corrected_value"]], r[H["corrected_unit"]], r[H["corrected_page"]]
            if dec not in DECISIONS: problems.append((pid8, f"bad decision {dec!r}")); continue
            if not reviewer: problems.append((pid8, "reviewer empty")); continue
            if dec in ("reject", "correct") and reason not in codes: problems.append((pid8, "reason code required")); continue
            cur.execute("""select extraction_id, ticker, indicator_id, period_fy, doc_id, page, value_num, value_text, value_bool,
                                  unit_normalised, unit_as_printed, quote, gate_quote, pass_no, run_id, i.value_type, r.taxonomy_version
                           from extractions e join indicators i using (indicator_id) join extraction_runs r using (run_id)
                           where e.pair_id::text like %s || '%%' and e.qc_status='pending' order by pass_no""", (pid8,))
            passes = cur.fetchall()
            if not passes: problems.append((pid8, "pair not found or already decided")); continue
            p1 = passes[0]
            (eid, ticker, iid, fy, doc_id, page, vnum, vtext, vbool, unorm, uprint, quote, gq, _, run_id, vtype, taxv) = p1
            if dec == "correct" and vtype == "numeric" and parse_number(cv) is None:
                problems.append((pid8, "correct needs a numeric corrected_value")); continue
            if a.dry_run: done[dec] += 1; continue
            for row in passes:
                cur.execute("""update extractions set qc_status=%s, qc_by=%s, qc_at=now(), qc_reason_code=%s, qc_note=%s,
                               qc_corrected_num=%s, qc_corrected_text=%s, qc_corrected_unit=%s, qc_corrected_page=%s where extraction_id=%s""",
                            ("approved" if dec == "approve" else "corrected" if dec == "correct" else "rejected" if dec == "reject" else "deferred",
                             reviewer, reason or None, note, parse_number(cv) if cv is not None else None,
                             None if vtype == "numeric" else (str(cv) if cv is not None else None), cu, cp, row[0]))
            if dec in ("approve", "correct"):
                if dec == "correct":
                    if vtype == "numeric": vnum = parse_number(cv)
                    elif vtype == "boolean": vbool = str(cv).strip().lower() in ("true", "yes", "ya", "1")
                    else: vtext = str(cv)
                    unit = cu or unorm or uprint; page = cp or page
                    q = quote if gq else ""
                else:
                    unit = unorm or uprint; q = quote
                # Supersede only the same disclosure: same issuer, indicator, year, document AND page.
                # Different pages of one report are different disclosures; if they disagree, both stay current
                # and the QC export flags the conflict until a reviewer rejects one (table beats narrative).
                cur.execute("""select obs_id from observations where ticker=%s and indicator_id=%s and period_fy=%s and doc_id=%s
                               and page=%s and superseded_by is null and is_sample=false""",
                            (ticker, iid, fy, doc_id, page))
                prev = [x[0] for x in cur.fetchall()]
                cur.execute("""insert into observations (ticker, indicator_id, period_fy, value_num, value_text, value_bool, unit, doc_id, page, quote,
                                                         quote_verified, extraction_method, extraction_model, extraction_run_id, source_org,
                                                         extraction_id, taxonomy_version, scope_note)
                               values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s, true,'llm',(select model_extract from extraction_runs where run_id=%s),%s,'SANARA',%s,%s,%s)
                               returning obs_id""",
                            (ticker, iid, fy, vnum, vtext, vbool, unit, doc_id, page, q or "[quote pending — corrected by QC, see extraction]",
                             run_id, run_id, eid, taxv, f"QC {dec} by {reviewer}" + (f": {note}" if note else "")))
                new_id = cur.fetchone()[0]
                for o in prev:
                    cur.execute("update observations set superseded_by=%s, supersede_reason='correction' where obs_id=%s", (new_id, o))
                cur.execute("update extractions set promoted_obs_id=%s where extraction_id=%s", (new_id, eid))
                if q:
                    cur.execute("select sector_idx from issuers where ticker=%s", (ticker,)); sec = (cur.fetchone() or [None])[0]
                    vrepr = f"{vnum:g} {unit}" if vnum is not None else (vtext or str(vbool))
                    cur.execute("""insert into examples (indicator_id, extraction_id, ticker, sector_idx, period_fy, quote, value_repr, page, approved_by)
                                   values (%s,%s,%s,%s,%s,%s,%s,%s,%s)""", (iid, eid, ticker, sec, fy, q, vrepr, page, reviewer))
                cur.execute("update issuers set coverage_status='covered', coverage_since=coalesce(coverage_since, current_date) where ticker=%s", (ticker,))
            done[dec] += 1
        if not a.dry_run: conn.commit()
    print("applied:", done)
    if problems:
        print(f"{len(problems)} rows skipped:", file=sys.stderr)
        for pid8, why in problems: print(f"  {pid8}: {why}", file=sys.stderr)


if __name__ == "__main__":
    main()
