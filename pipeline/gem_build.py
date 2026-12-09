"""Global Energy Monitor: Indonesian coal mines, their owners and workforce, matched to the Workers and Green Jobs companies.

Input  the two GEM workbooks as downloaded (Global Coal Mine Tracker, Global Energy Ownership Tracker); they stay outside
       the repo (the ownership tracker is ~65 MB). Only the Indonesian rows are kept.
Output taxonomy/workers-green-jobs/gem/  mines.csv, ownership.csv, production.csv, source.json   (filtered GEM data, CC BY 4.0)
       lib/wgj/gem.json                  per company: matched mines, equity share, GEM workforce (with accuracy), production

Matching uses GEM's own ownership paths ("Parent -> ... -> Company [x%] -> ... -> Mine [y%]"). A mine belongs to a company
when the company's GEM entity appears on a path to that mine; the company's equity share is the product of the shares from
that entity down to the mine. Unknown shares are kept as unknown, never assumed to be 100%.

  python3 -I pipeline/gem_build.py --gcmt "<Global Coal Mine Tracker ...xlsx>" --geot "<Global-Energy-Ownership-Tracker ...xlsx>"
"""
import argparse, csv, json, re, sys
from pathlib import Path
import openpyxl

COUNTRY = "Indonesia"
OUT = Path("taxonomy/workers-green-jobs/gem")
LIB = Path("lib/wgj/gem.json")
# GEM entity names for the companies (the Tbk listed entity). Matched case-insensitively against path nodes.
ENTITIES = {
    "AADI": ["PT Adaro Andalan Indonesia Tbk"], "ADRO": ["PT Alamtri Resources Indonesia Tbk", "PT Adaro Energy Indonesia Tbk"],
    "ADMR": ["PT Adaro Minerals Indonesia Tbk", "PT Alamtri Minerals Indonesia Tbk"], "BUMI": ["PT Bumi Resources Tbk"],
    "BYAN": ["PT Bayan Resources Tbk"], "DSSA": ["PT Dian Swastatika Sentosa Tbk"], "GEMS": ["PT Golden Energy Mines Tbk"],
    "HRUM": ["PT Harum Energy Tbk"], "INDY": ["PT Indika Energy Tbk"], "ITMG": ["PT Indo Tambangraya Megah Tbk"],
    "KKGI": ["PT Resource Alam Indonesia Tbk"], "MBAP": ["PT Mitrabara Adiperdana Tbk"], "PTBA": ["PT Bukit Asam Tbk", "PT Bukit Asam (Persero) Tbk"],
    "UNTR": ["PT United Tractors Tbk"], "DOID": ["PT Delta Dunia Makmur Tbk", "PT BUMA Internasional Grup Tbk"],
    "PTRO": ["PT Petrosea Tbk"], "MYOH": ["PT Samindo Resources Tbk"], "CUAN": ["PT Petrindo Jaya Kreasi Tbk"],
    "SMMT": ["PT Golden Eagle Energy Tbk"],
}
MINE_COLS = ["GEM Mine ID", "Mine Name", "Status", "Owners", "Parent Company", "Capacity (Mtpa)", "Production (Mtpa)",
             "Year of Production", "Mine Type", "Mining Method", "Workforce Size", "Workforce Accuracy", "Coal Type",
             "Opening Year", "Closing Year", "Prefecture, District", "State, Province", "Latitude", "Longitude",
             "Location Accuracy", "GEM Coal Mine Methane Emissions Estimate (M tonnes/yr)", "CMM Emissions (CO2e 100 years)",
             "GEM Wiki Page (ENG)", "Project Type", "Total Reserves (Proven and Probable, Mt)", "Year of Total Reserves Recorded",
             "Reserve to Production Ratio (R/P)", "Reported Life of Mine"]
NODE = re.compile(r"^(.*?)\s*\[(unknown|[\d.]+)\s*%\]$")


def rows(path, sheet):
    ws = openpyxl.load_workbook(path, read_only=True)[sheet]
    it = ws.iter_rows(values_only=True); h = [str(x).strip() if x else x for x in next(it)]
    for r in it:
        if r and any(r): yield dict(zip(h, r))


def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None


def norm(s): return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def below(path, names):
    """The part of an ownership path below the company's node (as a tuple of 'name [x%]' links), or None."""
    nodes = [n.strip() for n in str(path).split("->")]
    for i, n in enumerate(nodes):
        m = NODE.match(n)
        if norm(m.group(1) if m else n) in names: return tuple(nodes[i + 1:])
    return None


def share_of(links):
    """Product of the shares along one route; 'unknown' if any link is unknown."""
    share = 1.0
    for l in links:
        m = NODE.match(l)
        if not m or m.group(2) == "unknown": return "unknown"
        share *= float(m.group(2)) / 100
    return share


def summary(lst):
    op = [x for x in lst if str(x["status"]).lower() == "operating"]
    known = [x for x in op if x["share"] != "unknown" and x["workforce"] is not None]
    return {"operating": len(op), "workforceGross": sum(x["workforce"] or 0 for x in op),
            "workforceEquity": round(sum(x["workforce"] * x["share"] for x in known)),
            "workforceEstimated": sum(1 for x in op if x["workforceAccuracy"] == "Estimate"),
            "workforceMissing": sum(1 for x in op if x["workforce"] is None),
            "partialShare": sum(1 for x in op if x.get("routesUnknownShare"))}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--gcmt", required=True); ap.add_argument("--geot", required=True)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True); LIB.parent.mkdir(parents=True, exist_ok=True)

    mines = {r["GEM Mine ID"]: {c: r.get(c) for c in MINE_COLS} for r in rows(a.gcmt, "Non-closed mines") if r.get("Country / Area") == COUNTRY}
    closed = [r for r in rows(a.gcmt, "Closed mines") if r.get("Country / Area") == COUNTRY]
    prod = [r for r in rows(a.gcmt, "Historic Production (2018-2025)") if r.get("Country") == COUNTRY]
    own = [r for r in rows(a.geot, "Coal Mine Ownership") if r.get("GEM Mine ID") in mines]
    print(f"{len(mines)} non-closed and {len(closed)} closed Indonesian mines; {len(own)} ownership paths")

    with open(OUT / "mines.csv", "w", newline="") as f:
        w = csv.DictWriter(f, MINE_COLS); w.writeheader(); w.writerows(mines.values())
    ocols = ["GEM Mine ID", "Project", "Parent", "Parent GEM Entity ID", "Share", "Ownership Path", "Immediate Project Owner", "Status"]
    with open(OUT / "ownership.csv", "w", newline="") as f:
        w = csv.DictWriter(f, ocols, extrasaction="ignore"); w.writeheader(); w.writerows(own)
    pcols = ["GEM Mine ID", "Mine Name", "Status"] + [f"Coal Output (Annual, Mt) {y}" for y in range(2018, 2026)]
    with open(OUT / "production.csv", "w", newline="") as f:
        w = csv.DictWriter(f, pcols, extrasaction="ignore"); w.writeheader(); w.writerows(prod)

    out = {}
    for t, names in ENTITIES.items():
        ns = {norm(n) for n in names}; routes = {}
        for r in own:
            b = below(r["Ownership Path"], ns)
            # each ultimate parent repeats the chain below the company: keep distinct routes, then add them up
            if b is not None: routes.setdefault(r["GEM Mine ID"], set()).add(b)
        found = {}
        for mid, rs in routes.items():
            shares = [share_of(x) for x in rs]
            known = [x for x in shares if x != "unknown"]
            # a route with an unknown link adds an unknown amount: keep the known part and flag it
            found[mid] = (min(1.0, sum(known)), len(shares) - len(known)) if known else ("unknown", len(shares))
        lst = []
        for mid, (s, unk) in sorted(found.items()):
            m = mines[mid]; wf = num(m["Workforce Size"])
            lst.append({"id": mid, "name": m["Mine Name"], "status": m["Status"], "share": s if s == "unknown" else round(s, 4),
                        "routesUnknownShare": unk,
                        "workforce": round(wf) if wf is not None else None, "workforceAccuracy": m["Workforce Accuracy"],
                        "production": num(m["Production (Mtpa)"]), "productionYear": m["Year of Production"],
                        "district": m["Prefecture, District"], "province": m["State, Province"],
                        "lat": num(m["Latitude"]), "lon": num(m["Longitude"]), "wiki": m["GEM Wiki Page (ENG)"],
                        # closing year in GEM is usually the licence or contract end, not a planned closure; licences are often extended
                        "closingYear": int(num(m["Closing Year"])) if num(m["Closing Year"]) else None, "projectType": m["Project Type"] or None,
                        "reservesMt": num(m["Total Reserves (Proven and Probable, Mt)"]), "reservesYear": m["Year of Total Reserves Recorded"] or None,
                        "rp": num(m["Reserve to Production Ratio (R/P)"])})
        out[t] = {"mines": lst, **summary(lst)}

    # GEM still files the thermal-coal companies under Alamtri (ADRO), as before the 2024 demerger that moved them to
    # Adaro Andalan (AADI). ADRO now holds coal through Adaro Minerals (ADMR); every other ADRO mine is reassigned to AADI.
    admr = {x["id"] for x in out["ADMR"]["mines"]}
    moved = [x for x in out["ADRO"]["mines"] if x["id"] not in admr]
    if moved and not out["AADI"]["mines"]:
        for x in moved: x["note"] = "GEM lists it under Alamtri (pre-2024 structure); reassigned to Adaro Andalan after the demerger"
        out["AADI"]["mines"] = moved
        out["ADRO"]["mines"] = [x for x in out["ADRO"]["mines"] if x["id"] in admr]
        for t in ("AADI", "ADRO"): out[t].update(summary(out[t]["mines"]))
        print(f"ADRO/AADI: {len(moved)} pre-demerger mines reassigned to AADI")
    for t in out: print(f"{t}: {out[t]['operating']} operating mines, GEM workforce {out[t]['workforceGross']:,} gross / {out[t]['workforceEquity']:,} equity")

    # coal-fired power plants each company holds any share of (ownership tracker), operating units only: an outside figure for
    # "coal-fired power capacity owned", which reports state in prose rather than in a year-by-year table
    power = {t: {} for t in ENTITIES}
    for r in rows(a.geot, "Coal Plant Ownership"):
        path = str(r.get("Ownership Path"))
        for t, names in ENTITIES.items():
            b = below(path, {norm(n) for n in names})
            if b is None or str(r.get("Status")).lower() != "operating": continue
            u = power[t].setdefault(r["Project"], {"unit": r["Project"], "mw": num(r.get("Capacity (MW)")), "routes": set()}); u["routes"].add(b)
    for t in ENTITIES:
        units = []
        for u in power[t].values():
            sh = [share_of(x) for x in u["routes"]]; known = [x for x in sh if x != "unknown"]
            units.append({"unit": u["unit"], "mw": u["mw"], "share": round(min(1.0, sum(known)), 4) if known else "unknown"})
        out[t]["coalPower"] = {"units": sorted(units, key=lambda x: x["unit"]), "mwGross": round(sum(x["mw"] or 0 for x in units)),
                               "mwEquity": round(sum((x["mw"] or 0) * x["share"] for x in units if x["share"] != "unknown"))}
        if units: print(f"{t}: {len(units)} operating coal power units, {out[t]['coalPower']['mwGross']:,} MW gross / {out[t]['coalPower']['mwEquity']:,} MW equity")

    src = {"tracker": Path(a.gcmt).name, "ownership": Path(a.geot).name, "country": COUNTRY,
           "license": "CC BY 4.0", "attribution": "Global Energy Monitor, Global Coal Mine Tracker and Global Energy Ownership Tracker"}
    (OUT / "source.json").write_text(json.dumps(src, indent=1))
    LIB.write_text(json.dumps({"source": src, "companies": out}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
