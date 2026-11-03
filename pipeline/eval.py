"""Evaluate an extraction run against the gold set (hand-verified truth in `gold_observations`).

Per indicator and overall:
  recall     = gold rows for which the run produced a pass-1 extraction with the right value (tolerance 0.5% numeric)
  precision  = pass-1 extractions (disclosed=true) whose value matches gold, among those where a gold row exists
  agreement  = share of pairs where pass 1 and pass 2 agree
  gate_pass  = share of pass-1 rows passing all mechanical gates
Writes an eval_runs row and prints a table. Compare two runs (e.g. two taxonomy versions) with --compare.

  export DATABASE_URL=...
  python3 -I pipeline/eval.py --run run_xxx [--compare run_yyy]
  python3 -I pipeline/eval.py --gold-template > gold_template.csv      # columns for hand entry
  python3 -I pipeline/eval.py --load-gold gold.csv --by "Name"
"""
import argparse, csv, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from common import db, parse_number  # noqa: E402

GOLD_COLS = ["ticker", "indicator_id", "period_fy", "doc_id", "page", "value_num", "value_text", "value_bool", "unit", "quote"]


def match(vtype, gold, got):
    if vtype == "numeric":
        g, x = gold[0], got[0]
        if g is None or x is None: return False
        return abs(float(g) - float(x)) <= 0.005 * max(1.0, abs(float(g)))
    if vtype == "boolean": return gold[2] is not None and gold[2] == got[2]
    return (gold[1] or "").strip().lower() == (got[1] or "").strip().lower()


def evaluate(cur, run_id):
    cur.execute("select taxonomy_version, prompt_version, doc_ids from extraction_runs where run_id=%s", (run_id,))
    r = cur.fetchone()
    if not r: sys.exit("unknown run")
    taxv, pv, doc_ids = r
    cur.execute("select distinct ticker from documents where doc_id = any(%s)", (doc_ids,)); tickers = [x[0] for x in cur.fetchall()]
    cur.execute("""select g.ticker, g.indicator_id, g.period_fy, g.value_num, g.value_text, g.value_bool, i.value_type
                   from gold_observations g join indicators i using (indicator_id) where g.ticker = any(%s)""", (tickers,))
    gold = {(t, i, fy): (vn, vt, vb, vtype) for t, i, fy, vn, vt, vb, vtype in cur.fetchall()}
    cur.execute("""select ticker, indicator_id, period_fy, value_num, value_text, value_bool, disclosed, gate_quote, gate_period, gate_unit,
                          agreement, model_confidence from extractions where run_id=%s and pass_no=1""", (run_id,))
    ext = cur.fetchall()
    by = {}
    def bucket(i): return by.setdefault(i, {"gold": 0, "hit": 0, "pred": 0, "tp": 0, "pairs": 0, "agree": 0, "gated": 0})
    for k, g in gold.items(): bucket(k[1])["gold"] += 1
    hit_keys = set()
    for t, i, fy, vn, vt, vb, disc, gq, gp, gu, agr, conf in ext:
        b = bucket(i); b["pairs"] += 1
        if agr == "agree": b["agree"] += 1
        if gq and gp and (gu is None or gu): b["gated"] += 1
        if not disc: continue
        key = (t, i, fy)
        if key in gold:
            b["pred"] += 1
            if match(gold[key][3], gold[key][:3], (vn, vt, vb)):
                b["tp"] += 1
                if key not in hit_keys: hit_keys.add(key); b["hit"] += 1
    tot = {"gold": 0, "hit": 0, "pred": 0, "tp": 0, "pairs": 0, "agree": 0, "gated": 0}
    for b in by.values():
        for k in tot: tot[k] += b[k]
    def pr(b): return (b["tp"] / b["pred"]) if b["pred"] else None
    def rc(b): return (b["hit"] / b["gold"]) if b["gold"] else None
    report = {i: {"gold": b["gold"], "recall": rc(b), "precision": pr(b),
                  "agreement": (b["agree"] / b["pairs"]) if b["pairs"] else None,
                  "gate_pass": (b["gated"] / b["pairs"]) if b["pairs"] else None} for i, b in sorted(by.items())}
    cur.execute("""insert into eval_runs (run_id, taxonomy_version, prompt_version, n_gold, precision, recall, by_indicator)
                   values (%s,%s,%s,%s,%s,%s,%s)""", (run_id, taxv, pv, tot["gold"], pr(tot), rc(tot), json.dumps(report)))
    return taxv, pv, tot, report, pr(tot), rc(tot)


def fmt(x): return "   —" if x is None else f"{x:5.0%}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run"); ap.add_argument("--compare"); ap.add_argument("--gold-template", action="store_true")
    ap.add_argument("--load-gold"); ap.add_argument("--by", default="")
    a = ap.parse_args()
    if a.gold_template:
        print(",".join(GOLD_COLS)); return
    with db() as conn, conn.cursor() as cur:
        if a.load_gold:
            n = 0
            with open(a.load_gold, newline="", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    cur.execute("""insert into gold_observations (ticker, indicator_id, period_fy, doc_id, page, value_num, value_text, value_bool, unit, quote, entered_by)
                                   values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                                   on conflict (ticker, indicator_id, period_fy) do update set doc_id=excluded.doc_id, page=excluded.page,
                                     value_num=excluded.value_num, value_text=excluded.value_text, value_bool=excluded.value_bool, unit=excluded.unit,
                                     quote=excluded.quote, entered_by=excluded.entered_by, entered_at=now()""",
                                (r["ticker"], r["indicator_id"], int(r["period_fy"]), r.get("doc_id") or None, int(r["page"]) if r.get("page") else None,
                                 parse_number(r.get("value_num")), r.get("value_text") or None,
                                 None if not r.get("value_bool") else r["value_bool"].strip().lower() in ("true", "1", "yes"),
                                 r.get("unit") or None, r.get("quote") or None, a.by))
                    n += 1
            conn.commit(); print(f"gold rows upserted: {n}"); return
        if not a.run: sys.exit("give --run")
        taxv, pv, tot, rep, P, R = evaluate(cur, a.run); conn.commit()
        print(f"run {a.run}  taxonomy {taxv}  prompts {pv}  gold rows in scope: {tot['gold']}")
        print(f"{'indicator':22} {'gold':>4} {'recall':>7} {'precis':>7} {'agree':>7} {'gates':>7}")
        for i, b in rep.items():
            print(f"{i:22} {b['gold']:4d} {fmt(b['recall']):>7} {fmt(b['precision']):>7} {fmt(b['agreement']):>7} {fmt(b['gate_pass']):>7}")
        print(f"{'OVERALL':22} {tot['gold']:4d} {fmt(R):>7} {fmt(P):>7}")
        if a.compare:
            _, _, t2, rep2, P2, R2 = evaluate(cur, a.compare); conn.commit()
            print(f"\nvs {a.compare}: recall {fmt(R2)} -> {fmt(R)}   precision {fmt(P2)} -> {fmt(P)}")
            for i in sorted(set(rep) | set(rep2)):
                r1, r2 = rep.get(i, {}), rep2.get(i, {})
                if r1.get("recall") != r2.get("recall") or r1.get("precision") != r2.get("precision"):
                    print(f"  {i:22} recall {fmt(r2.get('recall'))} -> {fmt(r1.get('recall'))}   precision {fmt(r2.get('precision'))} -> {fmt(r1.get('precision'))}")


if __name__ == "__main__":
    main()
