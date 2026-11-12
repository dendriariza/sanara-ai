"""Publish the pipeline's own rows before human review, flagged review_state='unreviewed'.

One row per datapoint per document: the primary candidate from finalize.py.
  page / rule rows  -> published with value, page and quote, only if every mechanical check passed
  gap rows          -> published as not_disclosed ("not found by the pipeline")
  manual rows, and rows that failed a check -> not published (the site shows them as Not reviewed, no value)
Nothing here changes qc_status: the QC workbook for the same run still imports normally, and qc_import.py
replaces these rows with the reviewed ones.

  python3 pipeline/publish_unreviewed.py --tickers BBCA,BBTN,BBNI [--dry-run]
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from common import db, PROMPT_VERSION  # noqa: E402

SQL = """
select e.extraction_id, e.ticker, e.indicator_id, e.period_fy, e.doc_id, e.page, e.value_num, e.value_text, e.value_bool,
       e.value_normalised, e.unit_normalised, e.unit_as_printed, i.unit_default, e.quote, e.gate_quote, e.gate_period, e.gate_unit,
       e.run_id, i.value_type, x.taxonomy_version, x.model_extract, e.source_kind, e.boundary_note, e.agreement, x.prompt_version, e.qc_rank_reason
from extractions e join indicators i using (indicator_id) join extraction_runs x using (run_id)
where e.ticker = any(%s) and e.qc_primary and e.qc_status = 'pending' and e.pass_no = 1 and coalesce(i.status, 'active') = 'active'
order by e.ticker, e.indicator_id, e.created_at desc
"""

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tickers", required=True); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--replace-values", action="store_true", help="a newer reading replaces an existing not-reviewed number when the two differ and both passes agree")
    ap.add_argument("--changed-only", action="store_true", help="publish only rows extracted with the current prompt version or released by a second-pass quote")
    ap.add_argument("--require-agree", action="store_true", help="do not publish a page value the second pass did not confirm")
    a = ap.parse_args(); tickers = [t.strip().upper() for t in a.tickers.split(",") if t.strip()]
    out = {}
    with db() as conn, conn.cursor() as cur:
        cur.execute(SQL, (tickers,)); rows = cur.fetchall(); seen = set()
        for (eid, ticker, iid, fy, doc_id, page, vnum, vtext, vbool, vnorm, unorm, uprint, udef, quote, gq, gp, gu,
             run_id, vtype, taxv, model, kind, boundary, agreement, pv, why_rank) in rows:
            c = out.setdefault(ticker, {"value": 0, "gap": 0, "held_back": 0, "already": 0, "new": []})
            if (ticker, iid, fy) in seen: continue            # newest primary row wins
            seen.add((ticker, iid, fy))
            cur.execute("""select obs_id, review_state, disclosure_status, value_num, extraction_id from observations where ticker=%s and indicator_id=%s and period_fy=%s
                           and superseded_by is null and is_sample=false and review_state <> 'withdrawn' limit 1""", (ticker, iid, fy))
            prior = cur.fetchone(); replace_gap = None; replace_val = None
            if prior:
                # A machine "not found" row gives way when a later run finds a value that passes every check.
                # With --replace-values a machine number gives way to a different number from a newer reading. Reviewed rows are never touched.
                is_gap = prior[1] == "unreviewed" and prior[2] == "not_disclosed"
                is_num = prior[1] == "unreviewed" and prior[2] not in ("not_disclosed", "not_applicable") and prior[3] is not None
                if kind == "page" and is_gap: replace_gap = prior[0]
                elif kind == "page" and is_num and a.replace_values and vtype == "numeric" and prior[4] != eid: replace_val = prior
                elif kind == "gap" and a.replace_values and prior[1] == "unreviewed" and not is_gap:
                    # the newer reading found nothing where an older machine value was published: the value gives way to "not found"
                    c.setdefault("to_not_found", []).append(iid)
                    if not a.dry_run: cur.execute("update observations set review_state='withdrawn' where obs_id=%s", (prior[0],))
                else: c["already"] += 1; continue
            if kind == "manual": c["held_back"] += 1; continue
            if kind == "gap":
                c["gap"] += 1
                if a.dry_run: continue
                cur.execute("""insert into observations (ticker, indicator_id, period_fy, doc_id, page, quote, quote_verified, extraction_method,
                                 extraction_model, extraction_run_id, source_org, extraction_id, taxonomy_version, scope_note, disclosure_status, review_state)
                               values (%s,%s,%s,%s,0,'[not found by the pipeline — not reviewed]',false,'llm',%s,%s,'SANARA',%s,%s,
                                       'Machine-read, not reviewed','not_disclosed','unreviewed')""", (ticker, iid, fy, doc_id, model, run_id, eid, taxv))
                continue
            if vtype == "numeric":
                o_num, o_text, o_bool, unit = (vnorm if vnorm is not None else vnum), None, None, (unorm or udef or uprint)
            elif vtype == "boolean":
                o_num, o_text, o_bool, unit = None, None, vbool, None
            else:
                o_num, o_text, o_bool, unit = None, (vtext or None), None, None
            has_value = o_num is not None or o_bool is not None or bool(o_text)
            checks_ok = kind == "rule" or (gq is True and gp is not False and gu is not False)
            if a.require_agree and kind == "page" and agreement != "agree": checks_ok = False
            if a.changed_only and kind == "page" and not (pv == PROMPT_VERSION or "[quote from the second pass]" in (boundary or "")): checks_ok = False
            if not has_value or not checks_ok or not (quote or kind == "rule"):
                c["already" if (replace_gap or replace_val) else "held_back"] += 1; continue
            if replace_val is not None:
                old = float(replace_val[3])
                if agreement != "agree" or abs(float(o_num) - old) <= 1e-9 * max(1.0, abs(old)): c["already"] += 1; continue     # same figure: nothing to replace
                # Replace only when the old figure has lost its support (its page was read again and no longer gives it), or the new
                # figure ties out to another total. Two figures that both still stand are a conflict for the reviewer: the old one stays.
                cur.execute("""select count(*) from extractions x where x.ticker=%s and x.indicator_id=%s and x.period_fy=%s and x.qc_status='pending'
                                 and x.source_kind='page' and x.pass_no=1 and x.disclosed and x.qc_rank is not null and x.agreement='agree'
                                 and x.gate_quote and x.gate_period is not false and x.gate_unit is not false
                                 and abs(x.value_normalised - %s) <= 1e-9 * greatest(1, abs(%s))""", (ticker, iid, fy, old, old))
                old_stands = cur.fetchone()[0] > 0
                tied = any(k in (why_rank or "") for k in ("parts sum to total employees", "equals permanent + contract"))
                if old_stands and not tied:
                    c.setdefault("conflict", []).append(f"{iid}: site {old:g}, also {float(o_num):g} (p.{page})"); c["already"] += 1; continue
                c.setdefault("replaced", []).append(f"{iid}: {old:g} -> {float(o_num):g}")
                if not a.dry_run: cur.execute("update observations set review_state='withdrawn' where obs_id=%s", (replace_val[0],))
            c["value"] += 1; c["new"].append(f"{iid}={o_num if o_num is not None else (o_bool if o_bool is not None else (o_text or '')[:20])}"); c["replaced_gap"] = c.get("replaced_gap", 0) + (1 if replace_gap else 0)
            if a.dry_run: continue
            if replace_gap: cur.execute("update observations set review_state='withdrawn' where obs_id=%s", (replace_gap,))
            status = "disclosed_quantitative" if vtype in ("numeric", "boolean") else "disclosed_qualitative"
            note = "Machine-read, not reviewed" + (f". {boundary}" if boundary else "")
            cur.execute("""insert into observations (ticker, indicator_id, period_fy, value_num, value_text, value_bool, unit, doc_id, page, quote,
                             quote_verified, extraction_method, extraction_model, extraction_run_id, source_org, extraction_id, taxonomy_version,
                             scope_note, disclosure_status, review_state)
                           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,false,%s,%s,%s,'SANARA',%s,%s,%s,%s,'unreviewed')""",
                        (ticker, iid, fy, o_num, o_text, o_bool, unit, doc_id, page or 0, quote or "[derived from the document record]",
                         "rule" if kind == "rule" else "llm", model, run_id, eid, taxv, note, status))
        if a.dry_run: conn.rollback()
        else: conn.commit()
    for t in tickers:
        print(t, out.get(t, "no pending primary rows"))
    print("dry run, nothing saved" if a.dry_run else "published as unreviewed")

if __name__ == "__main__":
    main()
