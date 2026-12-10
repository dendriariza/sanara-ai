"""The transition ladder: every company's evidence, stage by stage. Writes lib/transition.json for the company Transition tab
and the Topics transition grid.

Stages (what a transitioning company would show, in order): Says, Funds, Builds, Hires, Trains, Where, plus Results.
Each item is one datapoint, with its latest value as printed, the year, the page, and where it comes from:
  report   read from the company's own report (Workers and Green Jobs, Climate and Emissions, transition module)
  outside  an outside source (GEM, BPS, ESCO scoring of the roles the report names)
A stage's status counts only report items: disclosed = the report gives it. Outside items are shown beside them, never counted.

Inputs: lib/tx/run.json, lib/ce/run_full.json, lib/wgj/gem.json, lib/wgj/regional.json, lib/wgj/esco_roles.json and the
Workers and Green Jobs readings (pipeline/wgj_analysis.load_all).
"""
import json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import wgj_analysis as W

RC = Path("lib/rc/run.json"); HR = Path("lib/hr/run.json"); TX = Path("lib/tx/run.json"); CE = Path("lib/ce/run_full.json"); GEM = Path("lib/wgj/gem.json")
REG = Path("lib/wgj/regional.json"); POWER = Path("lib/power.json"); ESCO = Path("lib/wgj/esco_roles.json"); OUT = Path("lib/transition.json")

STAGES = [
    ("says", "Says", "Has it committed to move away from coal?",
     [("ce", "TR01"), ("ce", "TR03"), ("tx", "X04b"), ("tx", "X01"), ("ce", "CR01"), ("wgj", "G15"), ("gem", "proposed")]),
    ("funds", "Funds", "Is money going to business outside coal?",
     [("tx", "X04a"), ("ce", "TR08"), ("tx", "X07"), ("tx", "TR10"), ("power", "pipeline")]),
    ("builds", "Builds", "Do non-coal and low-carbon assets exist, and how much coal power does it still own?",
     [("tx", "X06"), ("ce", "EN05"), ("ce", "EN06"), ("power", "operating"), ("power", "captive")]),
    # coal power read from the reports (TR07) found 1 of 19 even with the plant pages read: reports describe plants in prose,
    # not as a capacity figure. Global Energy Monitor's ownership data is shown instead until the reading is reliable.
    ("hires", "Hires", "Are green roles created, and are they counted?",
     [("wgj", "G08"), ("wgj", "G12"), ("tx", "X05"), ("hr", "HR01"), ("hr", "HR02"), ("hr", "HR03"), ("hr", "HR04"), ("esco", "roles"), ("power", "jobs")]),
    ("trains", "Trains", "Is it preparing its workforce?",
     [("tx", "X03"), ("wgj", "T01"), ("wgj", "T03"), ("wgj", "R01")]),
    ("where", "Where", "Where are its workers, and how much do those places depend on coal?",
     [("tx", "X12"), ("tx", "X09"), ("tx", "X10"), ("reg", "exposure"), ("gem", "licence"), ("gem", "reserves")]),
    ("results", "Results", "Is coal output and the footprint actually falling?",
     [("ce", "OP01"), ("ce", "EM01"), ("ce", "EM10"), ("ce", "EM15"), ("rc", "RC01"), ("rc", "RC02"), ("rc", "RC03")]),
]
SAME = {"EN05": "X06", "TR08": "X04a"}   # climate module item -> transition module item asking the same thing

# values read but not yet confirmed: shown as held back, not counted
HOLD = {("ITMG", "X07"): "Read as USD 5.7 million, but the page may describe planned rather than actual spending; held back until checked."}
# mine land readings corrected after a page check (value as printed on the page named); None = the reading is withdrawn
FIX = {
    ("PTBA", "RC01"): None,   # p.89/p.155: 1,711.68 ha is reclamation to date (of 2,598.80 ha revegetated), not the year's
    ("BUMI", "RC02"): None,   # p.10 "as of December 2025 ... had rehabilitated": does not say whether to date or in the year
    ("BUMI", "RC01"): {"value": "KPC 1,277.29 ha; Arutmin 328.97 ha", "year": 2025, "ref": "SR 2025 p. 174"},
    ("BUMI", "RC03"): {"value": "KPC 39,422.39 ha cleared to date (1,310.30 ha cleared in 2025); Arutmin 202.96 ha cleared in 2025", "year": 2025, "ref": "SR 2025 p. 174"},
    ("ITMG", "RC02"): {"value": "16,915 ha", "year": 2025, "ref": "SR 2025 p. 64"},   # the 6,259 ha on p.56 carries no label
    ("GEMS", "RC02"): {"value": "1,455.07 ha", "year": 2025, "ref": "SR 2025 p. 154"},   # 218.93 ha on p.155 is reclaimed since a reference date
    ("AADI", "RC01"): {"value": "622.15 ha", "year": 2025, "ref": "SR 2025 p. 12", "series": [{"year": 2023, "value": "475.24 ha"}, {"year": 2024, "value": "533.98 ha"}, {"year": 2025, "value": "622.15 ha"}]},
    ("ITMG", "RC03"): {"value": "Opened in the year: 691.07 ha (2023), 863.75 ha (2024), 1,283.31 ha (2025); no total to date printed", "year": 2025, "ref": "SR 2025 p. 64"},
    ("INDY", "RC01"): None,   # p.19: the 5,384.24 ha is reclamation to date, net of re-disturbance at Kideco, not the year's
    ("INDY", "RC02"): {"value": "5,384.24 ha (2024: 5,234.98; 2023: 5,879.42); falls when reclaimed land is disturbed again, mainly at Kideco", "year": 2025, "ref": "SR 2025 p. 17, 19"},
    ("SMMT", "RC03"): {"value": "372 ha (2024: 328; 2023: 130); the table title does not say whether yearly or to date", "year": 2025, "ref": "AR 2025 p. 190"},
    ("DOID", "RC02"): {"value": "189 ha, Commodore and Meandu mines, Australia", "year": 2024, "ref": "SR 2024 p. 113"},
}

# land reclaimed and newly opened in the same year, both from the report (page-checked): reclaimed per hectare opened
LAND = {
    "ITMG": [("Company", 475.82, 1283.31, "SR 2025 p. 64")],
    "BUMI": [("KPC", 1277.29, 1310.30, "SR 2025 p. 174"), ("Arutmin", 328.97, 202.96, "SR 2025 p. 174")],
    "GEMS": [("Company", 177.72, 9169.06 - 8138.44, "SR 2025 p. 154 (opened = growth in total footprint)")],
    "DSSA": [("Coal (GEMS)", 177.72, 9169.06 - 8138.44, "GEMS SR 2025 p. 154; DSSA AR 2025 p. 348")],
}

SRC = {"gem": "Global Energy Monitor (CC BY 4.0)", "reg": "GEM and BPS Sakernas", "esco": "SANARA match of roles named in the report to ESCO occupations"}


def fmt(c):
    v, u = str(c.get("value")), (c.get("unit") or "").strip()
    if u.upper() in ("Y/N", "YES/NO"): return {"Y": "Yes", "N": "No"}.get(v.strip().upper(), v)
    return v if not u or u in v or any(w in v for w in u.replace("/", " ").split() if len(w) > 2) else f"{v} {u}"


def run_item(run, t, i):
    for b in run.get(t, {}).get("blocks", []):
        for r in b["rows"]:
            if r["id"] != i: continue
            if "years" in r:
                ok = {y: c for y, c in r["years"].items() if c.get("state") == "ok"}
                if not ok: return {"name": r.get("name"), "disclosed": False}
                ys = sorted(ok)
                series = [{"year": int(y), "value": fmt(ok[y])} for y in ys]
                c = ok[ys[-1]]
                return {"name": r.get("name"), "disclosed": True, "value": fmt(c), "year": int(ys[-1]),
                        "ref": c.get("ref"), "series": series if len(series) > 1 else None}
            s = r.get("statement") or {}
            if s.get("state") == "ok" and str(s.get("answer", "")).strip() not in ("", "N", "Not stated", "None"):
                a = str(s.get("answer")).strip(); a = {"Y": "Yes"}.get(a.upper(), a)
                return {"name": r.get("name"), "disclosed": True, "value": a[:220], "ref": s.get("ref")}
            return {"name": r.get("name"), "disclosed": False}
    return None


HR_UNITS = Path("lib/hr/units.json")
HR_NOTE = {("CUAN", "HR03"): "Petrosea's hires, CUAN's subsidiary, as printed in CUAN's report; Petrosea's own report prints 7,836"}


def people(v):
    """Headcounts as printed use Indonesian thousands points (7.836 = 7,836 people); show them with commas, units in lower case."""
    v = re.sub(r"\b(\d{1,3})\.(\d{3})\b(?!\.\d)", r"\1,\2", str(v))
    return re.sub(r"\b(People|Employees)\b", lambda m: m.group(1).lower(), v)


def hr_units_item(t):
    """Headcount by business unit: agreed table rows with year or total columns (pipeline/hr_units.py), plus statements as printed."""
    if not HR_UNITS.exists(): return None
    u = json.loads(HR_UNITS.read_text()).get(t)
    if not u: return None
    parts, refs = [], []
    for x in u["units"][:8]:
        ys = sorted(x["years"]); last = ys[-1]
        trend = f" ({x['years'][ys[0]]:,} in {ys[0]})" if len(ys) > 1 else ""
        parts.append(f"{x['name']}: {x['years'][last]:,} in {last}{trend}"); refs.append(x["ref"])
    for n in u["notes"]:
        parts.append(n["text"]); refs.append(n["ref"])
    if not parts: return None
    return {"name": "Employees by business unit, segment or subsidiary", "disclosed": True, "value": "; ".join(parts)[:600],
            "ref": "; ".join(dict.fromkeys(refs))}


LENDERS = {}

# PLN, the state electricity utility, runs on the same ladder without the coal-mining datapoints: no mines, no mine land, and
# its workforce is not in the Workers and Green Jobs reading
UTILITIES = {"PLN"}
# PLN figures the automated reading missed, read from the pages named (SR 2025); they replace an empty row with the same id or are added
PAGE_READ = {"PLN": {
    "says": [("TR03", "Interim emission reduction target", "127 million t CO2e reduction by 2030 against a 2010 baseline, in support of Indonesia's NDC", "SR 2025 p. 137"),
             ("CR01", "Board oversight of climate", "A Sustainability Committee set up by Board of Directors decree (2021, renewed 2024) runs workstreams including coal plant retirement and decarbonisation of coal and gas plants, reporting to the Board of Directors; a Chief Technology, Engineering and Sustainability Officer post was created in 2025", "TNFD 2025 p. 20, 21"),
             ("PLN-RETIRE", "Coal plant retirement plan", "None yet: no coal-fired unit closed in 2025; a study on ending coal plants' operating period early is being prepared under Permen ESDM 10/2025, and coal plant retirement is a workstream of the Sustainability Committee. The assurance statement notes the company is focused on extending existing coal plants' economic life through retrofitting", "SR 2025 p. 138, 260; TNFD 2025 p. 21")],
    "funds": [("PLN-RUPTL", "Planned new capacity, electricity plan 2025-2034 (RUPTL)", "69.1 to 69.5 GW to 2034: about 42 GW renewable (17.06 GW solar, 11.69 GW hydro, 7.19 GW wind, 5.16 GW geothermal), 10.3 GW storage and 16.7 GW fossil, for a 34.3% renewable mix by 2034; the sustainability report's 52.83 GW counts renewables and storage together. First five years: 27.9 GW, including 3.5 GW of coal in final construction", "SR 2025 p. 22, 121; TNFD 2025 p. 51")],
    "builds": [("X06", "Renewable generating capacity", "Renewable share of electricity 15.75% in 2025 (14.10% in 2024); 2,000 MW of renewable capacity added in 2025; total installed capacity of PLN-owned plants 80,189 MW", "SR 2025 p. 58, 104, 129")],
    "hires": [("PLN-JOBS", "Jobs created by transition projects", "About 400 construction jobs at the Saguling floating solar plant", "SR 2025 p. 138")],
    "results": [("EM15", "Emissions data independently assured", "Yes, moderate assurance (AA1000AS v3, Type 2) covering climate management, by PT Sejahtera Rambah Asia", "SR 2025 p. 257, 258")],
    "trains": [("X03", "Reskilling or redeployment for coal workers", "Commits to redeploy employees affected by any early coal plant shutdown instead of dismissing them; no layoffs from the transition to end-2025; climate change training of trainers in December 2025", "SR 2025 p. 138")],
}}
NAMES = {"PLN": "PLN (Perusahaan Listrik Negara)"}


# outside facts worth showing beside a company's own figures, from GEM's ownership data (not counted)
OUTSIDE_EXTRA = {"PLN": {"builds": [("GEM-JAWA7", "Coal held through its renewables subsidiary (GEM ownership data)",
    "GEM records PLN Nusantara Renewables, the renewables subsidiary of PLN Nusantara Power, as the direct parent of PT Shenhua Guohua Pembangkitan Jawa Bali, "
    "owner of the 1,982 MW Jawa-7 coal plant (PLN 30%, China Shenhua 70%). The holding may date from the former PJB investment portfolio.",
    "Global Energy Monitor, Global Energy Ownership Tracker (November 2026, CC BY 4.0)")]}}


CONTRACTORS = {"UNTR", "DOID", "PTRO", "MYOH"}   # mining contractors: where coal jobs sit when mine owners outsource the digging


def applies(t, src, i):
    if t not in UTILITIES: return True
    # mining-only questions: coal output, mine closure, mining provinces, mine methane, non-coal revenue and capex (a utility's whole business is power)
    return not (src in ("wgj", "rc", "gem", "reg", "esco") or i in ("OP01", "X01", "X12", "EM10", "X04a", "X04b", "X07", "TR08", "X05"))


def power_rows(t, what, p):
    """Outside rows from GEM's Global Integrated Power and Coal Plant trackers: power it holds a share in, by fuel and stage."""
    SRCP = "Global Energy Monitor, Global Integrated Power and Coal Plant trackers (CC BY 4.0)"
    if not p or not p["units"]:
        v = ("GEM lists no power plants owned by the company" if p and p.get("entityFound") else
             "GEM's ownership data has no entry for this company yet, so its plants cannot be matched (after a demerger they may still sit under the former parent)")
        return [{"id": "GEM-POWER", "name": "Power plants it holds a share in (GEM)", "source": "outside", "disclosed": True, "value": v, "ref": SRCP}] if what == "operating" else []
    def line(stage):
        parts = []
        for f, st in sorted(p["fuels"].items(), key=lambda x: -x[1].get(stage, {}).get("gross", 0)):
            d = st.get(stage)
            if not d or not d["gross"]: continue
            eq = f"{d['equity']:,} MW at its share" + (f", share unknown for {d['unknownShare']} units" if d["unknownShare"] else "")
            parts.append(f"{f} {d['gross']:,} MW gross ({eq})")
        return "; ".join(parts)
    if what == "operating":
        v = line("operating") or "None operating"
        clean = [f for f in p["fuels"] if f in ("Solar", "Wind", "Hydro", "Geothermal", "Bioenergy") and p["fuels"][f].get("operating", {}).get("gross")]
        if not clean: v += ". GEM lists no operating solar, wind, hydro, geothermal or bioenergy plant for it (GEM covers utility-scale plants; small on-site solar may be missing)"
        return [{"id": "GEM-POWER", "name": "Operating power plants it holds a share in, by fuel (GEM)", "source": "outside", "disclosed": True, "value": v, "ref": SRCP}]
    if what == "pipeline":
        v = line("pipeline")
        return [{"id": "GEM-PIPELINE", "name": "Power plants under construction or planned, by fuel (GEM)", "source": "outside", "disclosed": True,
                 "value": v or "None listed", "ref": SRCP, "flag": "Coal" in (v or "")}]
    if what == "captive":
        cs = p["captiveCoal"]
        if not cs: return []
        plants = {}
        for u in cs:
            k = (u["plant"], u["captive"]); d = plants.setdefault(k, {"mw": 0, "status": set(), "lenders": set()}); d["mw"] += u["mw"] or 0; d["status"].add(u["status"])
            d["lenders"] |= LENDERS.get(u.get("id"), set())
        v = "; ".join(f"{pl} ({ind}): {d['mw']:,.0f} MW, {', '.join(sorted(d['status']))}"
                      + (f". Indonesian bank finance recorded by GEM: {', '.join(sorted(d['lenders']))}" if d["lenders"] else "") for (pl, ind), d in plants.items())
        return [{"id": "GEM-CAPTIVE", "name": "Coal plants powering its own industry, such as smelters (GEM)", "source": "outside", "disclosed": True,
                 "value": v, "ref": "Global Energy Monitor, Global Coal Plant Tracker (CC BY 4.0)", "flag": True}]
    if what == "jobs":
        return jobs_row(p)
    return []


# Jobs per MW: Rutovitz, Dominish and Downes (2015), Calculating global energy sector jobs: 2015 methodology update, ISF/UTS,
# Table 1 (OECD factors, p. 5) x the Non-OECD Asia regional multiplier for 2020 (Table 6, p. 15). Direct jobs only; the source calls
# the factors indicative. Manufacturing is left out (panels, turbines and boilers are mostly made abroad). Large-hydro factors are
# used for all hydro; oil uses the gas factors, as the source says. Batteries have no factor and are not counted.
JOB_F = {"Coal": (11.2, 0.14), "Gas": (1.3, 0.14), "Oil": (1.3, 0.14), "Nuclear": (11.8, 0.6), "Bioenergy": (14.0, 1.5), "Hydro": (7.4, 0.2),
         "Wind": (3.2, 0.3), "Solar": (13.0, 0.7), "Geothermal": (6.8, 0.4)}   # (construction job-years per MW, operation jobs per MW)
JOB_MULT = 2.3
CLEAN = {"Solar", "Wind", "Hydro", "Geothermal", "Bioenergy"}
JOB_SRC = ("Calculated from GEM capacity at the company's share x employment factors in Rutovitz, Dominish and Downes (2015), "
           "Calculating global energy sector jobs, ISF/UTS, Table 1 and Table 6 (Non-OECD Asia multiplier 2.3)")


def jobs_row(p):
    """Jobs its own power projects imply: construction job-years for plants in the pipeline, permanent operating jobs for plants running."""
    if not p or not p["units"]:
        return []
    build = {"clean": 0.0, "coal": 0.0, "other": 0.0}; run = {"clean": 0.0, "coal": 0.0, "other": 0.0}
    for f, st in p["fuels"].items():
        if f not in JOB_F: continue
        k = "clean" if f in CLEAN else "coal" if f == "Coal" else "other"
        c, o = JOB_F[f]
        build[k] += st.get("pipeline", {}).get("equity", 0) * c * JOB_MULT
        run[k] += st.get("operating", {}).get("equity", 0) * o * JOB_MULT
    if not any(build.values()) and not any(run.values()):
        return []
    def fmt(d, unit):
        parts = [f"{lab} about {round(d[k], -1):,.0f}" for k, lab in (("clean", "clean power"), ("coal", "coal power"), ("other", "gas and other")) if d[k] >= 5]
        return f"{unit}: " + ("; ".join(parts) if parts else "none")
    v = (fmt(build, "Construction work its planned plants imply, in job-years") + ". " + fmt(run, "Permanent jobs its operating plants imply")
         + ". Indicative: published jobs-per-MW factors, at its share of each plant; GEM covers utility-scale plants only")
    flag = build["coal"] > build["clean"]
    return [{"id": "GEM-JOBS", "name": "Jobs its own power projects imply, clean versus coal (calculated)", "source": "derived", "disclosed": True,
             "value": v, "ref": JOB_SRC, "flag": flag}]


def gem_mines(t, what, gem, reg):
    """Outside rows from GEM's Global Coal Mine Tracker: new mines still proposed, licences ending, reserves left."""
    ms = gem.get(t, {}).get("mines") or []
    if not ms:
        return [{"id": "GEM-MINES", "name": "Coal mines it holds a share in (GEM)", "source": "outside", "disclosed": True,
                 "value": "GEM lists no coal mines owned by the company (a contractor or a company without its own mines)", "ref": SRC["gem"]}] if what == "licence" else []
    op = [m for m in ms if m["status"] == "Operating"]
    if what == "proposed":
        pr = [m for m in ms if m["status"] == "Proposed" or (m.get("projectType") == "Expansion" and m["status"] == "Operating")]
        v = (f"{len(pr)} proposed: " + "; ".join(f"{m['name']} ({m['district']})" for m in pr)) if pr else "None listed"
        return [{"id": "GEM-PROPOSED", "name": "New coal mines still proposed (GEM)", "source": "outside", "disclosed": True, "value": v, "ref": SRC["gem"], "flag": bool(pr)}]
    if what == "licence":
        h = reg.get("horizon", 2035)
        known = [m for m in op if m.get("workforce") is not None]
        end = [m for m in known if m.get("closingYear") and m["closingYear"] <= h]
        tot, e = sum(m["workforce"] for m in known), sum(m["workforce"] for m in end)
        if not tot: return []
        yrs = sorted({m["closingYear"] for m in end})
        return [{"id": "GEM-LICENCE", "name": f"Workers at its mines whose licence ends by {h} (GEM)", "source": "outside", "disclosed": True,
                 "value": f"{e:,} of {tot:,} workers at its operating mines" + (f"; end years {', '.join(map(str, yrs))}" if yrs else "")
                          + ". GEM's closing year is usually the licence or contract end; licences are often extended.", "ref": SRC["gem"]}]
    if what == "reserves":
        sh = lambda m: m["share"] if isinstance(m["share"], (int, float)) else 0
        rs = [m for m in op if m.get("reservesMt")]
        if not rs: return []
        mt = sum(m["reservesMt"] * sh(m) for m in rs)
        both = [m for m in rs if m.get("production")]   # years left = reserves over output, both at its share, mines with both figures
        prod = sum(m["production"] * sh(m) for m in both); yrs = sum(m["reservesMt"] * sh(m) for m in both) / prod if prod else None
        return [{"id": "GEM-RESERVES", "name": "Coal reserves left at its mines (GEM)", "source": "outside", "disclosed": True,
                 "value": f"{mt:,.0f} Mt at its share" + (f"; about {yrs:.0f} years at current output" + ("" if len(both) == len(rs) else f" (the {len(both)} of {len(rs)} mines with an output figure)") if yrs else ""), "ref": SRC["gem"]}]
    return []


def main():
    rc = json.loads(RC.read_text()) if RC.exists() else None   # mine land: added to Results once the reading has run
    hr = json.loads(HR.read_text()) if HR.exists() else None   # workforce by business and contractors' commodity mix: added to Hires once read
    tx = json.loads(TX.read_text()); ce = json.loads(CE.read_text()); gem = json.loads(GEM.read_text())["companies"]
    reg = json.loads(REG.read_text()); pw = json.loads(POWER.read_text()); power = pw["companies"]
    global LENDERS
    LENDERS = {}
    for b in pw["finance"]["banks"]:
        for d in b["deals"]:
            for u in d.get("units", []): LENDERS.setdefault(u, set()).add(f"{b['name']} ({d['year']})" if d["year"] else b["name"]); esco = json.loads(ESCO.read_text())
    wg = W.load_all(); wg = wg[0] if isinstance(wg, tuple) else wg
    tickers = sorted(set(tx) & (set(wg) | UTILITIES))
    out = {"stages": [{"key": k, "name": n, "question": q} for k, n, q, _ in STAGES], "companies": {}}
    for t in tickers:
        stages = []
        for key, name, q, items in STAGES:
            rows = []
            for src, i in items:
                if src == "rc" and rc is None: continue
                if src == "hr" and hr is None: continue
                if not applies(t, src, i): continue
                if src in ("tx", "ce", "rc", "hr"):
                    it = run_item({"tx": tx, "ce": ce, "rc": rc, "hr": hr}[src], t, i)
                    if src == "hr" and i == "HR01": it = hr_units_item(t) or it
                    if src == "hr" and i == "HR04" and t not in CONTRACTORS and not (it and it.get("disclosed")): continue
                    if src == "hr" and it and it.get("value"): it = dict(it, value=people(it["value"]), series=[dict(x, value=people(x["value"])) for x in it["series"]] if it.get("series") else it.get("series"))
                    if src == "hr" and it and (t, i) in HR_NOTE: it = dict(it, value=f"{it.get('value')} ({HR_NOTE[(t, i)]})")
                    if src == "rc" and (t, i) in FIX:
                        f = FIX[(t, i)]
                        it = {"name": (it or {}).get("name") or i, "disclosed": False} if f is None else {"name": (it or {}).get("name") or i, "disclosed": True, "checked": True, "series": None, **f}
                    if it and (t, i) in HOLD: it = {"name": it["name"], "disclosed": False, "held": HOLD[(t, i)]}
                    if it: rows.append(dict(it, id=i, source="report"))
                elif src == "wgj":
                    y = max(wg[t]); r = wg[t][y].get(i)
                    if not r: continue
                    rows.append({"id": i, "name": r["name"], "source": "report", "disclosed": bool(r["disclosed"]), "year": int(y),
                                 "value": fmt(r) if r["disclosed"] else None,
                                 "ref": f"Report {y} p. {r['page']}" if r["disclosed"] and r.get("page") else None})
                elif src == "power":
                    rows += power_rows(t, i, power.get(t))
                elif src == "gem" and i != "coalPower":
                    rows += gem_mines(t, i, gem, reg)
                elif src == "gem":
                    cp = gem.get(t, {}).get("coalPower") or {}
                    if cp.get("units"):
                        rows.append({"id": "GEM-POWER", "name": "Operating coal power it holds a share in (GEM)", "source": "outside", "disclosed": True,
                                     "value": f"{cp['mwGross']:,} MW gross, {cp['mwEquity']:,} MW at its share ({len(cp['units'])} units)", "ref": SRC["gem"]})
                elif src == "esco":
                    rs = [r for r in esco.get(t, {}).get("roles", []) if r["tier"]]
                    if rs:
                        core = sum(r["tier"] == "Core green" for r in rs); gr = sum(r["tier"] == "Greening" for r in rs)
                        rows.append({"id": "ESCO", "name": "Green roles named in the report, scored with ESCO", "source": "outside", "disclosed": True,
                                     "value": f"{core} core green, {gr} greening roles named; no headcount", "ref": SRC["esco"]})
                elif src == "reg":
                    ds = (reg["companies"].get(t) or {}).get("districts") or []
                    ds = sorted([d for d in ds if d.get("share") is not None], key=lambda d: -d["share"])
                    if ds:
                        top = ds[0]
                        rows.append({"id": "EXPOSURE", "name": "Most coal-dependent district where it mines", "source": "outside", "disclosed": True,
                                     "value": f"{top['name']}: coal mines are {top['share']}% of district employment", "ref": SRC["reg"]})
            for i, nm, v, ref in OUTSIDE_EXTRA.get(t, {}).get(key, []):
                rows.append({"id": i, "name": nm, "source": "outside", "disclosed": True, "value": v, "ref": ref})
            for i, nm, v, ref in PAGE_READ.get(t, {}).get(key, []):
                row = {"id": i, "name": nm, "source": "report", "disclosed": True, "value": v, "ref": ref, "checked": True}
                hit = next((k for k, r in enumerate(rows) if r["id"] == i), None)
                if hit is None: rows.append(row)
                else: rows[hit] = row
            # the same fact read by two modules (renewable capacity, non-coal revenue) counts once
            by = {r["id"]: r for r in rows}
            rows = [r for r in rows if not (r["id"] in SAME and (not r["disclosed"] or r.get("held")) and SAME[r["id"]] in by) and not (r["id"] in SAME and r["disclosed"] and by.get(SAME[r["id"]], {}).get("value") == r.get("value"))]
            if key == "results" and t in LAND:
                v = "; ".join(f"{n}: {r / o:.2f} ha reclaimed per ha opened ({r:,.0f} reclaimed, {o:,.0f} opened)" if len(LAND[t]) > 1 else f"{r / o:.2f} ha reclaimed per ha opened ({r:,.0f} reclaimed, {o:,.0f} opened)" for n, r, o, _ in LAND[t])
                rows.append({"id": "LAND-RATIO", "name": "Land reclaimed per hectare newly opened, 2025 (from the report's figures)", "source": "derived", "disclosed": True,
                             "value": v + ". Below 1 means the open area is growing.", "ref": "; ".join(ref for *_, ref in LAND[t]), "checked": True})
            # count questions, not items: a climate item and the transition item asking the same thing are one question
            groups = {}
            for src, i in items:
                if not applies(t, src, i): continue
                if src in ("tx", "ce", "wgj") or (src == "rc" and rc is not None) or (src == "hr" and hr is not None and not (i == "HR04" and t not in CONTRACTORS)):
                    groups.setdefault(SAME.get(i, i), False)
            for r in rows:
                if r["source"] == "report" and r["disclosed"]: groups[SAME.get(r["id"], r["id"])] = True
            n, of = sum(groups.values()), len(groups)
            status = "none" if n == 0 else "partial" if n < max(2, of // 2) else "evidence"
            stages.append({"key": key, "disclosed": n, "of": of, "status": status, "items": rows})
        out["companies"][t] = {"name": NAMES.get(t, t), "kind": "utility" if t in UTILITIES else "coal", "stages": stages}
        print(t, " ".join(f"{s['key']} {s['disclosed']}/{s['of']}" for s in stages))
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
