"""Global Energy Monitor power data for Indonesia: every power unit by fuel and owner, captive coal, coal-plant finance.

Inputs (downloaded GEM workbooks, kept outside the repo; only Indonesian rows are kept):
  --gipt     Global Integrated Power Tracker (all fuels, owners, status, captive industry)
  --gcpt     Global Coal Plant Tracker (planned retirement, coal source, minemouth)
  --finance  Global Coal Project Finance Tracker (lenders and equity on coal plants)
  --geot     Global Energy Ownership Tracker (entity ownership: who owns whom, with shares)
Outputs:
  taxonomy/workers-green-jobs/gem/power_units.csv, coal_finance.csv, power_source.json   (filtered GEM data, CC BY 4.0)
  lib/power.json   per company: capacity by fuel and stage, gross and at its share, captive coal units
                   national: capacity by fuel, owner group, captive vs grid, fleet age
                   finance: financiers of Indonesian coal plants, deals per Indonesian bank

A unit belongs to a company when one of its immediate owners sits in the company's ownership tree (GEM Entity Ownership).
The company's share is the product of the shares down the tree times the owner's share in the unit, summed over distinct
routes. An unknown share anywhere on a route makes that route unknown: counted in gross, left out of the share figure.

  python3 -I pipeline/gem_power_build.py --gipt <...xlsx> --gcpt <...xlsx> --finance <...xlsx> --geot <...xlsx>
"""
import argparse, csv, json, re, sys
from collections import defaultdict
from pathlib import Path
import openpyxl

sys.path.insert(0, str(Path(__file__).parent))
from gem_build import ENTITIES as _E
ENTITIES = {**_E, "PLN": ["PT PLN (Persero)"]}   # the state utility: power only, not listed   # the same listed-entity names used for the mines

COUNTRY = "Indonesia"
OUT = Path("taxonomy/workers-green-jobs/gem"); LIB = Path("lib/power.json")
OPERATING = {"operating"}
PIPELINE = {"construction", "pre-construction", "announced", "permitted", "pre-permit"}
FUEL = {"coal": "Coal", "oil/gas": "Gas and oil", "utility-scale solar": "Solar", "wind": "Wind", "hydropower": "Hydro",
        "geothermal": "Geothermal", "bioenergy": "Bioenergy", "nuclear": "Nuclear"}
CLEAN = {"Solar", "Wind", "Hydro", "Geothermal", "Bioenergy"}
PLN = "E100000000537"
BANK = re.compile(r"(?i)\bbank\b|nisp|permata|cimb|eximbank")   # banks only: utilities and miners also appear as equity financiers
ALIAS = {"PT Bank Mandiri (Persero) Tbk": "Bank Mandiri", "PT Bank Rakyat Indonesia (BRI)": "Bank Rakyat Indonesia (BRI)", "Bank Negara Indonesia": "Bank Negara Indonesia (BNI)",
         "Bank Central Asia": "Bank Central Asia (BCA)",
         "Bank Pembangunan Daerah Sumatera Selatan dan": "Bank Sumsel Babel (Bank Pembangunan Daerah Sumatera Selatan dan Bangka Belitung)"}


def rows(path, sheet, header_hint=None):
    ws = openpyxl.load_workbook(path, read_only=True)[sheet]; it = ws.iter_rows(values_only=True)
    head = next(it)
    if header_hint:
        while header_hint not in head: head = next(it)
    for r in it:
        if r and any(v is not None for v in r): yield dict(zip(head, r))


def num(x):
    try: return float(str(x).replace(",", ""))
    except (TypeError, ValueError): return None


def shares(s):
    """'E1 [60%]; E2 [40%]' -> [(E1, 0.6), (E2, 0.4)]; a missing share is None."""
    out = []
    for part in str(s or "").split(";"):
        m = re.match(r"\s*(\S+)\s*(?:\[([\d.]+)%\])?", part)
        if m and m.group(1).startswith("E"): out.append((m.group(1), float(m.group(2)) / 100 if m.group(2) else None))
    return out


def tree(edges, root):
    """Every entity below root with root's share in it (None if any link on every route is unknown)."""
    best = {root: 1.0}
    def walk(e, s, seen):
        for child, sh in edges.get(e, ()):
            if child in seen: continue
            v = None if s is None or sh is None else s * sh
            prev = best.get(child, "absent")
            # several routes to one entity: add known shares; unknown only if no known route exists
            if prev == "absent": best[child] = v
            elif v is not None: best[child] = (prev or 0) + v
            walk(child, v, seen | {child})
    walk(root, 1.0, {root})
    return best


def main():
    ap = argparse.ArgumentParser(); [ap.add_argument(f"--{k}", required=True) for k in ("gipt", "gcpt", "finance", "geot")]
    a = ap.parse_args()

    ents = {r["Entity ID"]: r for r in rows(a.geot, "All Entities")}
    name_id = defaultdict(list)
    for i, r in ents.items():
        for k in ("Full Name", "Name"):
            if r[k]: name_id[re.sub(r"\s+", " ", str(r[k])).strip().lower()].append(i)
    edges = defaultdict(list)
    for r in rows(a.geot, "Entity Ownership"):
        sh = num(r["% Share of Ownership"]); edges[r["Interested Party ID"]].append((r["Subject Entity ID"], sh / 100 if sh is not None else None))
    roots = {t: sorted({i for n in ns for i in name_id.get(n.lower(), [])}) for t, ns in ENTITIES.items()}
    below = {}
    for t, ids in roots.items():
        acc = {}
        for i in ids:
            for e, s in tree(edges, i).items():
                # two names can be the same group (old and new listed entity): take the larger share, never add them
                acc[e] = s if e not in acc else (acc[e] if s is None else s if acc[e] is None else max(acc[e], s))
        below[t] = acc
    print("company roots:", {t: len(v) for t, v in roots.items()}, file=sys.stderr)

    gcpt = {r["GEM unit/phase ID"]: r for r in rows(a.gcpt, "Units") if r["Country/Area"] == COUNTRY}
    units = []
    for r in rows(a.gipt, "Power facilities"):
        if r["Country/area"] != COUNTRY: continue
        c = gcpt.get(r["GEM unit/phase ID"], {})
        units.append({"id": r["GEM unit/phase ID"], "fuel": FUEL.get(r["Type"], r["Type"]), "plant": r["Plant / Project name"], "unit": r["Unit / Phase name"],
                      "mw": num(r["Capacity (MW)"]), "status": r["Status"], "start": num(r["Start year"]), "retired": num(r["Retired year"]),
                      "plannedRetirement": num(c.get("Planned retirement")), "captive": r["Captive Industry Type"] or None,
                      "owners": r["Owner(s)"], "ownerIds": r["Owner(s) GEM Entity ID"], "parents": r["Parent(s)"], "parentIds": r["Parent(s) GEM Entity ID"],
                      "province": r["Subnational unit (state, province)"], "district": r["Major area (prefecture, district)"], "wiki": r["GEM.Wiki URL"]})
    OUT.mkdir(parents=True, exist_ok=True)
    cols = ["id", "fuel", "plant", "unit", "mw", "status", "start", "retired", "plannedRetirement", "captive", "owners", "ownerIds", "parents", "parentIds", "province", "district", "wiki"]
    with open(OUT / "power_units.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(units)

    # per company
    comp = {}
    for t in ENTITIES:
        mine = []
        for u in units:
            hit, known, share = False, True, 0.0
            for oid, osh in shares(u["ownerIds"]):
                if oid in below[t]:
                    hit = True; s = below[t][oid]
                    if s is None or osh is None: known = False
                    else: share += s * osh
            if not u["ownerIds"]:   # some units carry owner names without GEM IDs: match the listed entity's own name
                for part in str(u["owners"] or "").split(";"):
                    m = re.match(r"\s*(.+?)\s*(?:\[([\d.]+)%\])?\s*$", part)
                    if m and m.group(1).lower() in {n.lower() for n in ENTITIES[t]}:
                        hit = True
                        if m.group(2): share += float(m.group(2)) / 100
                        else: known = False
            if hit: mine.append(dict(u, share=round(share, 4) if known else None))
        by = defaultdict(lambda: defaultdict(lambda: {"gross": 0.0, "equity": 0.0, "unknownShare": 0}))
        for u in mine:
            st = "operating" if u["status"] in OPERATING else "pipeline" if u["status"] in PIPELINE else None
            if not st or not u["mw"]: continue
            b = by[u["fuel"]][st]; b["gross"] += u["mw"]
            if u["share"] is None: b["unknownShare"] += 1
            else: b["equity"] += u["mw"] * u["share"]
        fuels = {f: {s: {k: round(v) if k != "unknownShare" else v for k, v in d.items()} for s, d in st.items()} for f, st in by.items()}
        cap = [u for u in mine if u["fuel"] == "Coal" and u["captive"] and (u["status"] in OPERATING | PIPELINE)]
        comp[t] = {"fuels": fuels,
                   "captiveCoal": [{k: u[k] for k in ("id", "plant", "unit", "mw", "status", "captive", "share", "province", "start")} for u in sorted(cap, key=lambda x: (x["status"], x["plant"]))],
                   "units": len(mine), "entityFound": bool(roots[t])}
        if mine: print(t, {f: {s: (d["gross"], d["equity"]) for s, d in st.items()} for f, st in fuels.items()}, f"captive coal {len(cap)}", file=sys.stderr)

    # national
    def group(u):
        ps = shares(u["parentIds"])
        if not ps: return "Unknown"
        top = max(ps, key=lambda x: x[1] or 0)[0]
        if top == PLN: return "PLN (state)"
        for t in ENTITIES:
            if t == "PLN": continue   # PLN has its own group
            if top in roots[t] or top in below[t]: return "Listed coal companies we track"
        hq = (ents.get(top) or {}).get("Headquarters Country") or ""
        if hq == "Indonesia": return "Other Indonesian owners"
        return {"China": "China-based", "Japan": "Japan-based", "South Korea": "Korea-based"}.get(hq, "Other foreign" if hq else "Unknown")
    nat = {"byFuel": defaultdict(lambda: {"operating": 0.0, "pipeline": 0.0}), "coalByGroup": defaultdict(lambda: {"operating": 0.0, "pipeline": 0.0}),
           "coalCaptive": {"operating": {"captive": 0.0, "grid": 0.0}, "pipeline": {"captive": 0.0, "grid": 0.0}}, "captiveByIndustry": defaultdict(lambda: {"operating": 0.0, "pipeline": 0.0}),
           "coalAge": defaultdict(float), "plannedRetirement": []}
    for u in units:
        st = "operating" if u["status"] in OPERATING else "pipeline" if u["status"] in PIPELINE else None
        if not st or not u["mw"]: continue
        nat["byFuel"][u["fuel"]][st] += u["mw"]
        if u["fuel"] != "Coal": continue
        nat["coalByGroup"][group(u)][st] += u["mw"]
        nat["coalCaptive"][st]["captive" if u["captive"] else "grid"] += u["mw"]
        if u["captive"]: nat["captiveByIndustry"][u["captive"]][st] += u["mw"]
        if st == "operating" and u["start"]:
            age = 2026 - u["start"]; nat["coalAge"]["under 10 years" if age < 10 else "10 to 19 years" if age < 20 else "20 to 29 years" if age < 30 else "30 years or more"] += u["mw"]
        if st == "operating" and u["plannedRetirement"]: nat["plannedRetirement"].append({"plant": u["plant"], "unit": u["unit"], "mw": u["mw"], "year": int(u["plannedRetirement"]), "owners": u["parents"]})
    r0 = lambda d: {k: (round(v) if isinstance(v, float) else {kk: round(vv) for kk, vv in v.items()}) for k, v in d.items()}
    national = {"byFuel": r0(nat["byFuel"]), "coalByGroup": r0(nat["coalByGroup"]), "coalCaptive": r0(nat["coalCaptive"]),
                "captiveByIndustry": r0(nat["captiveByIndustry"]), "coalAge": r0(nat["coalAge"]),
                "plannedRetirement": sorted(nat["plannedRetirement"], key=lambda x: x["year"])}

    # owners of Indonesian coal power, ranked (owner cards on the topic page)
    own = defaultdict(lambda: {"operating": 0.0, "pipeline": 0.0, "plants": set(), "hq": None})
    for u in units:
        st = "operating" if u["status"] in OPERATING else "pipeline" if u["status"] in PIPELINE else None
        if u["fuel"] != "Coal" or not st or not u["mw"]: continue
        for (pid, sh), pname in zip(shares(u["parentIds"]), [re.sub(r"\s*\[[^\]]*\]", "", p).strip() for p in str(u["parents"]).split(";")]):
            if pid == "E100000132388" or sh in (None, 0): continue   # GEM's "unknown" placeholder
            o = own[pname]; o[st] += u["mw"] * sh; o["plants"].add(u["plant"]); o["hq"] = (ents.get(pid) or {}).get("Headquarters Country")
    owners = sorted(({"name": k, "hq": v["hq"], "operating": round(v["operating"]), "pipeline": round(v["pipeline"]), "plants": len(v["plants"])} for k, v in own.items()), key=lambda x: -(x["operating"] + x["pipeline"]))[:20]

    # finance
    fin = [r for r in rows(a.finance, "Data", header_hint="Financier") if r.get("Country/Area") == COUNTRY]
    fcols = ["Financier", "Financier Public or Private", "Financier Type", "Domestic/International", "Financier Country/Area", "Type of Finance", "Financing Status",
             "Close Year", "This Financier's Total Financing per Transaction", "Plant name", "Unit name", "Status", "Capacity (MW)", "Owner", "Parent", "Captive", "GEM unit/phase ID", "Wiki URL"]
    with open(OUT / "coal_finance.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fcols, extrasaction="ignore"); w.writeheader(); w.writerows(fin)
    deals, dunits = {}, defaultdict(set)
    for r in fin:   # one row per financier, plant, year and finance type (GEM repeats a deal per unit)
        k = (r["Financier"], r["Plant name"], r["Close Year"], r["Type of Finance"])
        if k not in deals: deals[k] = r
        dunits[k].add(r["GEM unit/phase ID"])
    byc = defaultdict(lambda: {"plants": set(), "deals": 0, "since2021": 0})
    banks = defaultdict(lambda: {"plants": set(), "deals": [], "known": 0.0, "unknownAmount": 0, "type": None})
    for (fn, plant, yr, typ), r in deals.items():
        fn0 = fn; c = r["Financier Country/Area"] or "Unknown"; y = num(yr)
        byc[c]["plants"].add(plant); byc[c]["deals"] += 1; byc[c]["since2021"] += bool(y and y >= 2021)
        if c == COUNTRY and fn and BANK.search(fn):
            fn = re.sub(r"\s+", " ", fn).strip(); fn = ALIAS.get(fn, fn); b = banks[fn]; b["plants"].add(plant); b["type"] = r["Financier Type"]; amt = num(r["This Financier's Total Financing per Transaction"])
            if amt: b["known"] += amt
            else: b["unknownAmount"] += 1
            b["deals"].append({"plant": plant, "units": sorted(dunits[(fn0, plant, yr, typ)]), "year": int(y) if y else None, "type": typ, "usd": amt, "captive": r.get("Captive") or None,
                               "plantStatus": r["Status"], "owner": r["Owner"], "parent": r["Parent"]})
    finance = {"byCountry": sorted(({"country": c, "plants": len(v["plants"]), "deals": v["deals"], "since2021": v["since2021"]} for c, v in byc.items()), key=lambda x: -x["deals"]),
               "banks": sorted(({"name": k, "type": v["type"], "plants": len(v["plants"]), "dealCount": len(v["deals"]), "knownUsd": round(v["known"]), "unknownAmount": v["unknownAmount"],
                                 "since2021": sum(1 for d in v["deals"] if d["year"] and d["year"] >= 2021), "captive": sum(1 for d in v["deals"] if d["captive"]),
                                 "deals": sorted(v["deals"], key=lambda d: -(d["year"] or 0))} for k, v in banks.items()), key=lambda x: -x["dealCount"]),
               "deals": len(deals), "unknownFinancier": sum(1 for (fn, *_), r in deals.items() if fn in ("Unknown", "TBD") or (r["Financier Country/Area"] or "Unknown") == "Unknown")}

    src = {"gipt": Path(a.gipt).name, "gcpt": Path(a.gcpt).name, "finance": Path(a.finance).name, "geot": Path(a.geot).name,
           "licence": "CC BY 4.0, Global Energy Monitor", "country": COUNTRY}
    (OUT / "power_source.json").write_text(json.dumps(src, indent=1))
    LIB.write_text(json.dumps({"source": src, "companies": comp, "national": national, "owners": owners, "finance": finance}, ensure_ascii=False, indent=1, default=list))
    print(f"{len(units)} units, {len(fin)} finance rows -> {LIB}", file=sys.stderr)


if __name__ == "__main__":
    main()
