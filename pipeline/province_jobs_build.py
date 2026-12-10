"""Where coal jobs sit and whether that is changing: workers by sector in the coal provinces, from BPS Sakernas (August round).

Input   taxonomy/workers-green-jobs/bps/data/employed_by_province_sector_0000.json (BPS WebAPI var 2333, fetched by bps_fetch.py)
Output  lib/wgj/province_jobs.json
Sectors are BPS lapangan usaha (KBLI). Sector data cannot tell green jobs from others: mining (B) is where coal jobs sit; electricity
and gas (D), water and waste (E) and construction (F) are where transition work would show up, among much else. BPS leaves out
cells with a relative standard error of 50% or more; those stay empty here.
"""
import json, re
from pathlib import Path

SRC = Path("taxonomy/workers-green-jobs/bps/data/employed_by_province_sector_0000.json")
OUT = Path("lib/wgj/province_jobs.json")
PROV = {"1600": "South Sumatra", "6200": "Central Kalimantan", "6300": "South Kalimantan", "6400": "East Kalimantan", "6500": "North Kalimantan", "9999": "Indonesia"}
KEEP = {"A": "Farming, forestry, fishing", "B": "Mining and quarrying", "C": "Manufacturing", "D": "Electricity and gas", "E": "Water and waste",
        "F": "Construction", "Total": "All sectors"}


def main():
    raw = json.loads(SRC.read_text()); out = {}
    for yr, d in sorted(raw.items()):
        if d.get("data-availability") != "available": continue
        sec = {}
        for t in d["turvar"]:
            m = re.match(r"([A-Z])\s", t["label"]); k = "Total" if t["label"].strip().lower() == "total" else (m.group(1) if m else None)
            if k in KEEP: sec[str(t["val"])] = k
        prov = {str(v["val"]): v["label"] for v in d["vervar"]}
        nat = next((c for c, l in prov.items() if l.strip().upper() == "INDONESIA"), None)
        aug = next((str(t["val"]) for t in d["turtahun"] if t["label"].strip().lower().startswith("agustus")), None)
        if not aug: continue                       # the year's August round not out yet
        th = str(d["tahun"][0]["val"]); var = str(d["var"][0]["val"])
        for code, name in PROV.items():
            c = nat if code == "9999" else code
            if not c: continue
            row = {}
            for tv, k in sec.items():
                v = d["datacontent"].get(f"{c}{var}{tv}{th}{aug}")
                row[k] = int(v) if isinstance(v, (int, float)) else None
            if row.get("Total"): out.setdefault(name, {})[yr] = row
    res = {"source": "BPS, Sakernas August round, workers aged 15+ by province and sector (WebAPI var 2333)", "sectors": KEEP, "provinces": {}}
    for name, years in out.items():
        ys = sorted(years)
        res["provinces"][name] = {"years": {y: years[y] for y in ys},
                                   "miningShare": {y: round(100 * years[y]["B"] / years[y]["Total"], 2) if years[y].get("B") and years[y].get("Total") else None for y in ys}}
    OUT.write_text(json.dumps(res, indent=1))
    for n, p in res["provinces"].items(): print(n, {y: (v.get("B"), p["miningShare"][y]) for y, v in p["years"].items()})


if __name__ == "__main__":
    main()
