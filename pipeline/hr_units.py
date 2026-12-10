"""Headcount by business unit from the hr reading's tables: rows both readings tagged HR01 and agree on cell for cell.

Input   taxonomy/hires/runs/*.json (latest run per document), from pipeline/gpf_run.py --dataset hr
Output  lib/hr/units.json
A value is taken only from a column the report labels as a year ("2025", "2025 Total Employees", "2025 (Employees)") or as
"Total" (read as the report year). Columns split by gender, status or citizenship are not added up: the report does not print
those totals, so neither do we. Statements tagged HR01 (group totals, contractor counts) are kept as printed.
"""
import glob, json, re
from pathlib import Path

OUT = Path("lib/hr/units.json")
YEAR = re.compile(r"^\s*(20\d\d)(\s*(Total Employees|\(Employees\)|Employees|Total))?\s*$", re.I)


def num(s):
    s = str(s).strip()
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", s): s = s.replace(".", "")      # Indonesian thousands
    s = s.replace(",", "")
    return int(s) if re.fullmatch(r"\d+", s) else None


def main():
    latest = {}
    for f in sorted(glob.glob("taxonomy/hires/runs/*.json")):
        d = json.loads(Path(f).read_text()); latest[d["run"]["doc"]] = d
    out = {}
    for d in latest.values():
        tk, label, fy = d["run"]["ticker"], d["run"]["label"], d["run"]["fy"]
        rows, notes = {}, {}
        for key, r in d["readings"].items():
            page, rd = key.split(":")
            for tb in r.get("tables", []):
                cols = tb.get("columns") or []
                for row in tb.get("rows", []):
                    if row.get("datapoint_id") != "HR01": continue
                    rows.setdefault((page, row["label"].strip(), tuple(cols), tuple(row["cells"])), set()).add(rd)
            for st in r.get("statements", []):
                if st.get("datapoint_id") == "HR01" and st.get("answer"):
                    notes.setdefault(page, (st["answer"], st.get("quote", "")))
        units = {}
        for (page, name, cols, cells), seen in rows.items():
            if len(seen) < 2: continue                                       # both readings must agree
            years = {}
            for c, v in zip(cols, cells):
                m = YEAR.match(c or ""); n = num(v)
                if n is None: continue
                if m: years[m.group(1)] = n
                elif (c or "").strip().lower() == "total": years[str(fy)] = n
            if not years: continue
            nm = re.sub(r"\s*-\s*Total$", "", name)
            u = units.setdefault(nm, {"name": nm, "years": {}, "ref": f"{label} p. {page}"})
            for y, n in years.items(): u["years"].setdefault(y, n)
        # the same unit printed in two tables under slightly different names: keep the shorter name
        dedup = {}
        for u in sorted(units.values(), key=lambda u: len(u["name"])):
            k = tuple(sorted(u["years"].items()))
            if k not in dedup: dedup[k] = u
        units = {u["name"]: u for u in dedup.values()}
        if units or notes:
            out[tk] = {"units": sorted(units.values(), key=lambda u: -max(u["years"].values())),
                       "notes": [{"text": a, "quote": q, "ref": f"{label} p. {p}"} for p, (a, q) in sorted(notes.items(), key=lambda x: int(x[0]))]}
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for tk, v in out.items():
        print(tk, [(u["name"], u["years"]) for u in v["units"]][:6], [n["text"][:90] for n in v["notes"]])


if __name__ == "__main__":
    main()
