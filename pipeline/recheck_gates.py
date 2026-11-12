"""Re-apply the current number handling and gates to rows already extracted (no model calls).

For every pending, numeric, page-sourced extraction:
  - value_normalised is recomputed from the model's printed value (double scaling, ratio reading, scale words)
  - gate_quote is set false when the figure is not in the quote
  - gate_unit is recomputed when it had failed (a unit the list did not know at the time)
  - gate_period is recomputed from the table view for rows extracted with one (year by column position)
Machine-read observations published from those rows (review_state='unreviewed') are corrected or withdrawn to match.
  python3 pipeline/recheck_gates.py [--dry-run]
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from common import db, load_taxonomy, normalise, number_in_quote, period_matches, stated_all, stated_zero, quote_lines_on_page  # noqa: E402
from extract import year_by_position  # noqa: E402

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    with db() as conn, conn.cursor() as cur:
        _, tax = load_taxonomy(cur); tax = {i["indicator_id"]: i for i in tax}
        cur.execute("""select e.extraction_id, e.ticker, e.indicator_id, e.raw_json, e.quote, e.value_normalised, e.gate_quote,
                              e.gate_unit, e.gate_period, e.period_fy, e.pass_no, p.text_layout
                       from extractions e join indicators i using (indicator_id)
                            left join document_pages p on p.doc_id = e.doc_id and p.page = e.page
                       where e.qc_status='pending' and e.source_kind='page' and e.disclosed and i.value_type='numeric'""")
        changed_val = changed_gate = changed_unit = changed_year = withdrawn = corrected = released = 0
        for eid, ticker, iid, raw, quote, vnorm, gq, gu, gp, fy, pass_no, layout in cur.fetchall():
            vnorm = float(vnorm) if vnorm is not None else None
            ind = tax.get(iid)
            if not ind: continue
            r = raw if isinstance(raw, dict) else json.loads(raw or "{}")
            # year by column position, for rows that were extracted with a table view
            if layout and "year_check" in r:
                pos, how = year_by_position(r, layout, fy)
                per = (r.get("period_as_printed") or "").strip()
                ngp = pos if pos is not None else period_matches(per, fy)
                note = how if pos is not None else (f"model label ({how})" if how else "model label")
                if ngp != gp or note != r.get("year_check"):
                    if ngp != gp: changed_year += 1; print(f"  year   {ticker} {iid} pass {pass_no}: {gp} -> {ngp}  ({note})")
                    if not a.dry_run:
                        r["year_check"] = note
                        cur.execute("update extractions set gate_period=%s, raw_json=%s where extraction_id=%s", (ngp, json.dumps(r), eid))
            if r.get("calc"): continue          # calculated rows are checked on their inputs at extraction time
            vp = r.get("value_as_printed")
            nv, nu, ngu = normalise(vp, r.get("unit_as_printed"), r.get("multiplier_as_printed"), ind)
            ngq = gq
            if gq and not r.get("quote_check") and not number_in_quote(vp, quote) and not stated_all(ind, vp, quote): ngq = False
            # held back only because no figure is printed, where the rule says an "all employees" statement is recorded as 100
            if gq is False and stated_all(ind, vp, quote) and ("[figure not in quote]" in (r.get("why_not") or "") or r.get("quote_check") == "figures on page"):
                ngq = True; released += 1; print(f"  all=100 {ticker} {iid} pass {pass_no}: {str(quote)[:100]!r}")
            val_diff = nv is not None and vnorm is not None and abs(nv - vnorm) > 1e-9 * max(1.0, abs(vnorm))
            unit_fix = gu is False and ngu is not False
            if val_diff:
                changed_val += 1; print(f"  value  {ticker} {iid}: {vnorm} -> {nv}  (printed {vp!r} {r.get('unit_as_printed')!r} {r.get('multiplier_as_printed')!r})")
            if ngq != gq and ngq is False:
                changed_gate += 1; print(f"  gate   {ticker} {iid}: figure {vp!r} not in quote {str(quote)[:90]!r}")
            if unit_fix:
                changed_unit += 1; print(f"  unit   {ticker} {iid}: {r.get('unit_as_printed')!r} now read as {nu!r}")
            if a.dry_run or not (val_diff or ngq != gq or unit_fix): continue
            cur.execute("update extractions set value_normalised=%s, value_num=%s, gate_quote=%s where extraction_id=%s",
                        (nv if val_diff else vnorm, nv if val_diff else vnorm, ngq, eid))
            if unit_fix: cur.execute("update extractions set gate_unit=%s, unit_normalised=%s where extraction_id=%s", (ngu, nu, eid))
            if ngq is False:
                cur.execute("update observations set review_state='withdrawn' where extraction_id=%s and review_state='unreviewed'", (eid,))
                withdrawn += cur.rowcount
            elif val_diff:
                cur.execute("update observations set value_num=%s where extraction_id=%s and review_state='unreviewed'", (nv, eid))
                corrected += cur.rowcount
        # rows the model marked disclosed, dropped only because the number was written as a word ("no employees with disabilities")
        cur.execute("""select e.extraction_id, e.pair_id::text, e.ticker, e.indicator_id, e.raw_json, e.quote, e.period_fy, e.pass_no, p.text, p.text_layout
                       from extractions e join indicators i using (indicator_id)
                            left join document_pages p on p.doc_id = e.doc_id and p.page = e.page
                       where e.qc_status='pending' and e.source_kind='page' and not e.disclosed and i.value_type='numeric'
                         and e.raw_json::jsonb->>'disclosed' = 'true' and e.raw_json::jsonb->>'why_not' like '%%[no parseable number]%%'""")
        revived = 0; touched = set()
        for eid, pair_id, ticker, iid, raw, quote, fy, pass_no, text, layout in cur.fetchall():
            ind = tax.get(iid); r = raw if isinstance(raw, dict) else json.loads(raw or "{}")
            if not ind or r.get("calc_numerator"): continue
            v = stated_zero(ind, r)
            if v is None: continue
            vp = f"{v:g}"
            nv, nu, ngu = normalise(vp, r.get("unit_as_printed"), r.get("multiplier_as_printed"), ind)
            if nv is None: continue
            if r.get("quote_check"): gq = number_in_quote(vp, text or "") if len((text or "").strip()) >= 40 else None
            else: gq = bool(quote_lines_on_page(quote or "", text or "", layout or "") and number_in_quote(vp, quote or ""))
            gp = period_matches((r.get("period_as_printed") or "").strip(), fy)
            revived += 1; touched.add(pair_id); print(f"  word   {ticker} {iid} pass {pass_no}: {vp} from {str(quote)[:80]!r} (quote {gq}, year {gp})")
            if a.dry_run: continue
            r["value_as_printed"] = vp; r["why_not"] = (r.get("why_not") or "").replace("[no parseable number]", "").strip()
            cur.execute("""update extractions set disclosed=true, value_num=%s, value_normalised=%s, unit_normalised=%s, gate_quote=%s, gate_period=%s,
                             gate_unit=%s, raw_json=%s where extraction_id=%s""", (nv, nv, nu, gq, gp, ngu, json.dumps(r), eid))
        if not a.dry_run:
            for pid in touched:       # both passes now disclosed with the same figure -> agree
                cur.execute("""update extractions e set agreement = case when (select count(*) from extractions x where x.pair_id=e.pair_id and x.disclosed) = 2
                                 and (select count(distinct x.value_normalised) from extractions x where x.pair_id=e.pair_id) = 1 then 'agree' else 'disagree' end
                               where e.pair_id=%s""", (pid,))
        print(f"numbers written as words revived {revived}")
        if a.dry_run: conn.rollback()
        else: conn.commit()
        print(f"values changed {changed_val}, figure-in-quote failed {changed_gate}, all-employees rows released {released}, units re-read {changed_unit}, year checks changed {changed_year}, "
              f"published rows corrected {corrected}, withdrawn {withdrawn}" + (" (dry run)" if a.dry_run else ""))

if __name__ == "__main__":
    main()
