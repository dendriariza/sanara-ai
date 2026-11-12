"""Re-apply the current number handling and gates to rows already extracted (no model calls).

For every pending, numeric, page-sourced extraction:
  - value_normalised is recomputed from the model's printed value (fixes double scaling, ratio reading)
  - gate_quote is set false when the figure is not in the quote
Machine-read observations published from those rows (review_state='unreviewed') are corrected or withdrawn to match.
  python3 pipeline/recheck_gates.py [--dry-run]
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from common import db, load_taxonomy, normalise, number_in_quote  # noqa: E402

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    with db() as conn, conn.cursor() as cur:
        _, tax = load_taxonomy(cur); tax = {i["indicator_id"]: i for i in tax}
        cur.execute("""select e.extraction_id, e.ticker, e.indicator_id, e.raw_json, e.quote, e.value_normalised, e.gate_quote
                       from extractions e join indicators i using (indicator_id)
                       where e.qc_status='pending' and e.source_kind='page' and e.disclosed and i.value_type='numeric'""")
        changed_val = changed_gate = withdrawn = corrected = 0
        for eid, ticker, iid, raw, quote, vnorm, gq in cur.fetchall():
            vnorm = float(vnorm) if vnorm is not None else None
            ind = tax.get(iid)
            if not ind: continue
            r = raw if isinstance(raw, dict) else json.loads(raw or "{}")
            if r.get("calc"): continue          # calculated rows are checked on their inputs at extraction time
            vp = r.get("value_as_printed")
            nv, _, _ = normalise(vp, r.get("unit_as_printed"), r.get("multiplier_as_printed"), ind)
            ngq = gq
            if gq and not number_in_quote(vp, quote): ngq = False
            val_diff = nv is not None and vnorm is not None and abs(nv - vnorm) > 1e-9 * max(1.0, abs(vnorm))
            if val_diff:
                changed_val += 1; print(f"  value  {ticker} {iid}: {vnorm} -> {nv}  (printed {vp!r} {r.get('unit_as_printed')!r} {r.get('multiplier_as_printed')!r})")
            if ngq != gq:
                changed_gate += 1; print(f"  gate   {ticker} {iid}: figure {vp!r} not in quote {str(quote)[:90]!r}")
            if a.dry_run or not (val_diff or ngq != gq): continue
            cur.execute("update extractions set value_normalised=%s, value_num=%s, gate_quote=%s where extraction_id=%s",
                        (nv if val_diff else vnorm, nv if val_diff else vnorm, ngq, eid))
            if ngq is False:
                cur.execute("update observations set review_state='withdrawn' where extraction_id=%s and review_state='unreviewed'", (eid,))
                withdrawn += cur.rowcount
            elif val_diff:
                cur.execute("update observations set value_num=%s where extraction_id=%s and review_state='unreviewed'", (nv, eid))
                corrected += cur.rowcount
        if a.dry_run: conn.rollback()
        else: conn.commit()
        print(f"values changed {changed_val}, gates failed {changed_gate}, published rows corrected {corrected}, withdrawn {withdrawn}"
              + (" (dry run)" if a.dry_run else ""))

if __name__ == "__main__":
    main()
