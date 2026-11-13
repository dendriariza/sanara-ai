"""Aggregate a third-party lending dataset for one bank into lib/gpf/external.json.

The input file is not kept in this repository. Only totals by borrower group and by year and sector are written,
for loans and credit facilities from 2016 onward. Usage: python pipeline/gpf_external.py <rows.csv> [bank name]
"""
import csv, json, sys, collections, pathlib

FIRST, LAST = 2016, 2025            # 2026 is a part year in the file and is left out of the yearly chart


def main():
    path, bank = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "Bank Mandiri")
    groups, years, total, under = collections.Counter(), collections.defaultdict(collections.Counter), 0.0, 0.0
    for r in csv.DictReader(open(path, newline="")):
        if r["Bank"] != bank: continue
        try: y, a = int(r["Year"]), float(r["AmountUSDMillions"])
        except ValueError: continue
        if y < FIRST: continue
        if "issuance" in r["Type"]: under += a; continue          # underwriting is not lending
        total += a; groups[r["Group"]] += a
        if y <= LAST: years[y][r["Sector"] if r["Sector"] in ("Palm oil", "Pulp & paper") else "Other"] += a
    top = groups.most_common(10)
    out = {"bank": bank, "from": FIRST, "to": 2026, "unit": "USD million", "lending": round(total, 1), "underwriting": round(under, 1), "groups": len(groups),
           "top": [{"name": g, "amount": round(a, 1)} for g, a in top], "rest": round(total - sum(a for _, a in top), 1),
           "years": [{"year": y, **{k: round(years[y][k], 1) for k in ("Palm oil", "Pulp & paper", "Other")}} for y in range(FIRST, LAST + 1)]}
    p = pathlib.Path(__file__).resolve().parent.parent / "lib" / "gpf" / "external.json"
    p.write_text(json.dumps(out, indent=1) + "\n"); print("external:", out["lending"], "lending,", out["groups"], "groups ->", p)


if __name__ == "__main__":
    main()
