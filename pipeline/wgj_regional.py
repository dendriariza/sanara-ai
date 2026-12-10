"""Regional exposure for Workers and Green Jobs: GEM mine workforce placed in BPS districts and provinces.

Inputs  lib/wgj/gem.json, taxonomy/workers-green-jobs/gem/mines.csv  (pipeline/gem_build.py)
        taxonomy/workers-green-jobs/bps/data/*.json                  (pipeline/bps_fetch.py)
Output  lib/wgj/regional.json
  districts  every district with an operating coal mine: BPS employment (all sectors, latest year), open unemployment
             rate where the province publishes it by district, GEM workforce of the operating mines there, and the share
  provinces  BPS employment in mining and quarrying (sector B, August) against GEM coal-mine workforce
  companies  per company: GEM workforce (gross and at equity share) and the districts its mines are in

GEM district names are English and irregular ("East Kutai", "Gunungmas", "Tabalong; Balangan"); they are translated and
matched to BPS district names. A mine listed in several districts has its workforce split evenly between them (flagged).
Names that do not match are listed under "unmatched", never guessed.
"""
import csv, json, re
from collections import defaultdict
from pathlib import Path

GEM = Path("lib/wgj/gem.json"); MINES = Path("taxonomy/workers-green-jobs/gem/mines.csv")
BPS = Path("taxonomy/workers-green-jobs/bps/data"); OUT = Path("lib/wgj/regional.json")
HORIZON = 2035   # "licence ends by": GEM's closing year for Indonesian mines is usually the licence or contract end, often extended
DIRS = {"east": "timur", "west": "barat", "north": "utara", "south": "selatan", "central": "tengah"}
# GEM spellings and sub-district names -> BPS district name
ALIAS = {"gunungmas": "gunung mas", "kapaus": "kapuas", "murar enim": "muara enim", "kutai kartanegara regency": "kutai kartanegara",
         "north penajam paser": "penajam paser utara", "south balangan": "balangan", "satui": "tanah bumbu", "palaran": "kota samarinda",
         "samarinda": "kota samarinda", "tarakan": "kota tarakan", "sawahlunto": "kota sawah lunto", "banyuasin": "banyu asin", "tanah merah": "kota samarinda",
         "pusat": None, "west sumatra": None, "south pesisir": "pesisir selatan"}
PROV = {"Aceh": "ACEH", "Bengkulu": "BENGKULU", "Central Kalimantan": "KALIMANTAN TENGAH", "East Kalimantan": "KALIMANTAN TIMUR",
        "Jambi": "JAMBI", "North Kalimantan": "KALIMANTAN UTARA", "Riau": "RIAU", "South Kalimantan": "KALIMANTAN SELATAN",
        "South Sulawesi": "SULAWESI SELATAN", "South Sumatra": "SUMATERA SELATAN", "West Sumatra": "SUMATERA BARAT"}


def norm(s): return re.sub(r"[^a-z ]", "", re.sub(r"<[^>]+>", "", str(s)).lower()).strip()


def translate(name):
    n = norm(name)
    if n in ALIAS: return ALIAS[n]
    w = n.split()
    if len(w) >= 2 and w[0] in DIRS: return " ".join(w[1:] + [DIRS[w[0]]])  # East Kutai -> kutai timur
    return n


def cell(r, v, t, th, tt):
    """BPS datacontent key: vervar + var + turvar + tahun + turtahun."""
    return r["datacontent"].get(f"{v}{r['var'][0]['val']}{t}{th}{tt}")


def latest(f):
    d = json.loads(f.read_text()); y = max(d, key=int); return y, d[y]


def main():
    gem = json.loads(GEM.read_text())["companies"]
    owners = defaultdict(set)
    for t, c in gem.items():
        for m in c["mines"]: owners[m["id"]].add(t)

    # BPS district employment: all sectors added up, latest year; districts keyed by code with province from the code
    y_emp, r = latest(BPS / "employed_by_district_sector_0000.json")
    th = r["tahun"][0]["val"]; tt = r["turtahun"][0]["val"]
    dist, prov_name = {}, {}
    for v in r["vervar"]:
        code, label = int(v["val"]), re.sub(r"<[^>]+>", "", v["label"]).strip()
        if code % 100 == 0: prov_name[code // 100] = label; continue
        tot = sum(x or 0 for x in (cell(r, code, s["val"], th, tt) for s in r["turvar"]))
        dist[code] = {"code": code, "name": label, "province": None, "employed": tot or None}
    for d in dist.values(): d["province"] = prov_name.get(d["code"] // 100)
    by_name = defaultdict(list)
    for d in dist.values():
        by_name[norm(d["name"])].append(d)
        if not norm(d["name"]).startswith("kota "): by_name["kab " + norm(d["name"])].append(d)

    # open unemployment rate by district, where the province publishes it
    for f in BPS.glob("unemployment_rate_district_*.json"):
        y, rr = latest(f); th2 = rr["tahun"][0]["val"]
        pcode = int(f.stem.rsplit("_", 1)[1]) // 100
        for v in rr["vervar"]:
            val = cell(rr, v["val"], rr["turvar"][0]["val"], th2, rr["turtahun"][0]["val"])
            # provincial tables use either BPS district codes or their own row ids: match by code, else by name in the province
            d = dist.get(int(v["val"])) or next((x for x in by_name.get(norm(v["label"]), []) if x["code"] // 100 == pcode), None)
            if d and val is not None: d.update(unemploymentRate=val, unemploymentYear=y)

    # place each operating mine
    unmatched, placed = defaultdict(int), defaultdict(lambda: {"workforce": 0, "ending": 0, "estimated": 0, "split": 0, "mines": []})
    for m in csv.DictReader(MINES.open()):
        if m["Status"] != "Operating": continue
        wf = float(m["Workforce Size"]) if m["Workforce Size"] not in ("", None) else None
        close = int(float(m["Closing Year"])) if m.get("Closing Year") not in ("", None) else None
        names = [x for x in re.split(r"[,;]", m["Prefecture, District"] or "") if x.strip()]
        want = PROV.get(m["State, Province"])
        hits = []
        for n in names:
            key = translate(n)
            if key is None: unmatched[n.strip()] += 1; continue
            cands = [d for d in by_name.get(key, []) + by_name.get("kota " + key, []) if not want or d["province"] == want] or by_name.get(key, [])
            if len(cands) == 1: hits.append(cands[0])
            else: unmatched[f"{n.strip()} ({m['State, Province']})"] += 1
        for d in hits:
            p = placed[d["code"]]
            share = (wf or 0) / len(hits)
            p["workforce"] += share; p["split"] += len(hits) > 1
            if close is not None and close <= HORIZON: p["ending"] += share
            p["estimated"] += m["Workforce Accuracy"] == "Estimate"
            p["mines"].append({"id": m["GEM Mine ID"], "name": m["Mine Name"], "workforce": round(share) if wf is not None else None,
                               "accuracy": m["Workforce Accuracy"] or None, "closingYear": close, "companies": sorted(owners.get(m["GEM Mine ID"], []))})

    districts = []
    for code, p in placed.items():
        d = dict(dist[code]); wf = round(p["workforce"])
        end = round(p["ending"])
        d.update(gemWorkforce=wf, employedYear=y_emp, share=round(100 * wf / d["employed"], 2) if d["employed"] else None,
                 workforceLicenceEnding=end, shareLicenceEnding=round(100 * end / d["employed"], 2) if d["employed"] else None,
                 minesEstimated=p["estimated"], minesSplit=p["split"], mines=sorted(p["mines"], key=lambda x: -(x["workforce"] or 0)))
        districts.append(d)
    districts.sort(key=lambda d: -(d["share"] or 0))

    # provinces: BPS mining and quarrying employment (August) vs GEM coal workforce
    # latest year that has the August round (the 2026 table may carry February only)
    allp = json.loads((BPS / "employed_by_province_sector_0000.json").read_text())
    y_p = max((y for y, x in allp.items() if any(k.endswith("255") for k in x["datacontent"])), key=int); rp = allp[y_p]
    sec = next(s["val"] for s in rp["turvar"] if s["label"].startswith("B "))
    tot = next(s["val"] for s in rp["turvar"] if s["label"].strip() == "Total")
    aug = next((s["val"] for s in rp["turtahun"] if "agust" in s["label"].lower()), rp["turtahun"][-1]["val"])
    thp = rp["tahun"][0]["val"]
    gem_prov = defaultdict(int)
    for d in districts: gem_prov[d["province"]] += d["gemWorkforce"]
    provinces = []
    for v in rp["vervar"]:
        name = re.sub(r"<[^>]+>", "", v["label"]).strip()
        if name not in gem_prov: continue
        mining, allw = cell(rp, v["val"], sec, thp, aug), cell(rp, v["val"], tot, thp, aug)
        provinces.append({"name": name, "year": y_p, "miningEmployed": mining, "employed": allw, "gemCoalWorkforce": gem_prov[name],
                          "miningShare": round(100 * mining / allw, 2) if mining and allw else None})
    provinces.sort(key=lambda p: -(p["miningShare"] or 0))

    companies = {}
    for t, c in gem.items():
        ds, de = defaultdict(int), defaultdict(int)
        for d in districts:
            for m in d["mines"]:
                if t in m["companies"]:
                    ds[d["code"]] += m["workforce"] or 0
                    if m["closingYear"] is not None and m["closingYear"] <= HORIZON: de[d["code"]] += m["workforce"] or 0
        companies[t] = {"workforceGross": c["workforceGross"], "workforceEquity": c["workforceEquity"], "operatingMines": c["operating"],
                        "estimatedMines": c["workforceEstimated"], "missingWorkforce": c["workforceMissing"],
                        "districts": [{"code": k, "name": dist[k]["name"], "province": dist[k]["province"], "workforce": w, "workforceLicenceEnding": de[k],
                                       "share": next(d["share"] for d in districts if d["code"] == k)} for k, w in sorted(ds.items(), key=lambda x: -x[1])]}

    OUT.write_text(json.dumps({"source": {"gem": json.loads(GEM.read_text())["source"], "bps": {"employedYear": y_emp, "provinceYear": y_p}},
                               "horizon": HORIZON, "districts": districts, "provinces": provinces, "companies": companies,
                               "unmatched": dict(sorted(unmatched.items()))}, ensure_ascii=False, indent=1))
    print(f"{len(districts)} districts, {len(provinces)} provinces; unmatched: {dict(unmatched) or 'none'}")
    for d in districts[:12]:
        u = d.get("unemploymentRate")
        print(f"  {d['name']} ({d['province']}): GEM {d['gemWorkforce']:,} of {d['employed'] or 0:,.0f} employed = {d['share']}%"
              + ("" if u is None else f"; unemployment {u}%"))
    for p in provinces: print(f"  {p['name']}: BPS mining {p['miningEmployed']:,.0f} ({p['miningShare']}% of jobs) vs GEM coal {p['gemCoalWorkforce']:,}")


if __name__ == "__main__":
    main()
