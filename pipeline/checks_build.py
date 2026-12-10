"""Checks: company disclosures set against outside sources. Writes lib/checks.json, read by the company pages.

Labels (definitions on the Method page)
  checked           an outside figure for the same thing and year agrees within the threshold
  differs           it does not; "reason" says why when the cause is known (boundary, demerger, contractor volumes)
  outside_estimate  an independent figure that is not like for like (GEM workforce, GEM methane where nothing is disclosed)
  pending           the comparison is designed but one side is not read or downloaded yet

Thresholds: production 5%; methane 25% (GEM's figure is an emission-factor estimate); workforce is only flagged when one
side is more than twice the other.

Production: GEM's annual output of the mines the company holds at least 50% of (the mines it consolidates), summed; a
year is compared only when GEM has a figure for every one of those mines. GEM compiles output from company filings and
government data, so a match is consistency, not independent proof; the Method page says so.
"""
import csv, json, re
from pathlib import Path

RUN = Path("lib/ce/run_full.json"); GOLD = Path("taxonomy/climate-emissions/gold.json")
GEM = Path("lib/wgj/gem.json"); PROD = Path("taxonomy/workers-green-jobs/gem/production.csv")
MINES = Path("taxonomy/workers-green-jobs/gem/mines.csv"); WGJ = Path("lib/wgj/analysis.json")
OUT = Path("lib/checks.json"); TRACE = Path("lib/trace.json")
YEARS = ["2022", "2023", "2024", "2025"]
CONTRACTORS = {"DOID", "MYOH", "PTRO"}   # mining contractors: the volume they report is moved for clients, not their own mines
GEM_SRC = {"label": "Global Energy Monitor, Global Coal Mine Tracker (August 2026)", "url": "https://globalenergymonitor.org/projects/global-coal-mine-tracker/"}
NOTES = {  # known reasons a comparison differs, by (ticker, check, year); year None = every year
    ("ADRO", "production", None): "ADRO's own report counts the group before the 2024 demerger in 2022; GEM's mines for ADRO are the Adaro Minerals mines it holds now.",
    ("HRUM", "workforce", None): "HRUM's employee count includes its nickel subsidiaries; GEM counts coal-mine sites only.",
    ("AADI", "production", None): "GEM still files these mines under Alamtri; they are assigned to AADI here after the 2024 demerger.",
}


def num(raw, unit):
    """Report figures come with mixed separators ('47,19', '3.625.466', '53,454,837**'). Returns million tonnes."""
    s = re.sub(r"[^\d.,]", "", str(raw)); u = str(unit).lower()
    if not s: return None
    if re.fullmatch(r"\d{1,3}(\.\d{3})+,\d+", s): s = s.replace(".", "").replace(",", ".")   # 379.756,94
    elif re.fullmatch(r"\d{1,3}(\.\d{3}){2,}", s): s = s.replace(".", "")
    elif re.fullmatch(r"\d{1,3}(,\d{3})+", s): s = s.replace(",", "")
    elif re.fullmatch(r"\d+,\d{1,2}", s): s = s.replace(",", ".")
    else: s = s.replace(",", "")
    try: v = float(s)
    except ValueError: return None
    million = any(k in u for k in ("million", "juta", "mt")) and not re.search(r"\bton(s|nes)?\)?\*?$", u.replace("million", "").strip()) or v < 1000
    return v if million else v / 1e6


# captive coal plants (GEM Coal Plant Tracker) against what the report says about them; page-checked by reading the pages named
POWER_SRC = {"label": "Global Energy Monitor, Global Coal Plant Tracker (July 2026)", "url": "https://globalenergymonitor.org/projects/global-coal-plant-tracker/"}
CAPTIVE = {
    "PTBA": ("checked", "1,250 MW off-grid coal power plant for MIND ID Group smelters", "SR 2025 p. 193", "Mempawah SGAR power station, 1,200 MW, pre-construction (aluminium)",
             "The report names the plant and its size; GEM's figure is within 5%."),
    "CUAN": ("checked", "680 MW coal-fired power plant in the Feni Haltim Industrial Park", "SR 2025 p. 11, 14", "East Halmahera power station, 680 MW, pre-construction (nickel)",
             "Same plant, same capacity."),
    "HRUM": ("checked", "Smelters rely on coal: IMI on the industrial estate's captive plant, WMI on its own steam power plants; no capacity given", "SR 2025 p. 134",
             "Weda Bay power station, 380 MW operating (nickel), held about 11%", "Mentioned as a source of electricity; no capacity, so only the fact of captive coal is confirmed."),
    "ADRO": ("differs", "Names PT Kalimantan Energi Lestari Indonesia among its coal-fired power subsidiaries, with no capacity; the aluminium smelter is presented next to the 1,375 MW Mentarang hydropower project as a source of environmentally friendly electricity",
             "SR 2025 p. 46, 55", "AlamTri Aluminum Smelter power station, 2,120 MW under construction or announced (aluminium)",
             "The report does not say that the smelter's power comes from a coal plant or how large it is; GEM lists 2,120 MW of coal being built for it."),
}


# what each report says about mine closure, page-checked (every mining licence holder must have an approved closure plan and
# guarantee by law; the question is whether the report publishes a plan with dates and what happens to the workers)
CLOSURE = {
    "BUMI": ("Mine closure named as part of operational planning and risk management; no closure dates or plan for workers", "SR 2025 p. 10, 15"),
    "PTBA": ("One mining licence expired on 25 October 2025 and is in the mine closure process; no group closure schedule or plan for workers", "SR 2025 p. 59"),
    "MBAP": ("Post-mining environmental control and reclamation described; no closure dates or plan for workers", "SR 2025 p. 32, 109"),
    "HRUM": ("Reclamation and mine closure guarantees placed and withdrawn; target to strengthen responsible mine closure; no closure dates or plan for workers", "SR 2025 p. 35, 36, 45"),
    "GEMS": ("Refers to its approved Mine Closure Plan (RPT) as a planning basis, without publishing it; no closure dates or plan for workers", "SR 2025 p. 105"),
    "UNTR": ("Reclamation once a site reaches its final condition; no closure dates or plan for workers", "SR 2025 p. 139"),
    "AADI": ("Post-mining programmes carried out under the applicable planning documents; no closure dates or plan for workers", "SR 2025 p. 62"),
    "BYAN": ("Reclamation and revegetation from pre-mining to post-mining described; no closure dates or plan for workers", "SR 2025 p. 89"),
    "DSSA": ("Mine closure and rehabilitation under approved post-mining plans, covering 7,863.97 ha; no closure dates or plan for workers", "AR 2025 p. 413"),
    "ITMG": ("Reclamation and post-mining activity (475.82 ha reclaimed, voids backfilled); no closure dates or plan for workers", "SR 2025 p. 64"),
    "SMMT": ("Provision for reclamation and mine closure in the accounts, and mine closure named in group planning; no closure dates or plan for workers", "AR 2025 p. 86, 232, 250"),
}

# new mines GEM lists as proposed, against what the report says (searched by mine and company name, pages read)
PROPOSED = {
    "AADI": ("differs", "None of the three named", None, "Bhakti Energi Persada (East Kutai), Pari (Mahakam Ulu), Ratah (Murung Raya, West Kutai)",
             "The report does not mention these concessions or any plan for new mines; GEM lists them as proposed."),
    "BYAN": ("checked", "Orkida and Sumber Api named in the group structure; Bara Sejati's licence extended in August 2024; no development plan stated", "SR 2025 p. 38, 90",
             "Bara Sejati, Dermaga Energi, Orkida Makmur, Sumber Api (all Kutai Kartanegara)", "The concessions are disclosed as holdings, not as planned new mines."),
    "ITMG": ("checked", "PT Nusa Persada Resources (NPR) named, 'not yet operational'", "SR 2025 p. 23, 94", "NPR (North Barito)", "Same project, disclosed as not yet operating."),
}


def pln_checks():
    """PLN's own figures (SR 2025, page-checked) against GEM's power units it holds."""
    import csv
    pw = json.loads(Path("lib/power.json").read_text())["companies"]["PLN"]["fuels"]
    allu = list(csv.DictReader(open("taxonomy/workers-green-jobs/gem/power_units.csv")))
    # PLN's units: PLN in the parent list, or named as owner where GEM gives no parent
    units = [u for u in allu if "E100000000537" in (u["parentIds"] or "") or (not u["parentIds"] and re.search(r"\bPLN\b", u["owners"] or ""))]
    nat25 = sum(float(u["mw"]) for u in allu if u["status"] == "operating" and u["start"] and float(u["start"]) >= 2025 and u["mw"] and u["fuel"] in ("Solar", "Wind", "Hydro", "Geothermal", "Bioenergy"))
    op = lambda f: pw.get(f, {}).get("operating", {}).get("gross", 0); pl = lambda f: pw.get(f, {}).get("pipeline", {}).get("gross", 0)
    clean = ("Solar", "Wind", "Hydro", "Geothermal", "Bioenergy")
    from collections import defaultdict
    new25 = defaultdict(float)
    for u in units:
        if u["status"] == "operating" and u["start"] and float(u["start"]) >= 2025 and u["mw"]: new25[u["fuel"]] += float(u["mw"])
    ret = sorted({(u["plant"], int(float(u["plannedRetirement"]))) for u in units if u["status"] == "operating" and u["plannedRetirement"] and u["fuel"] == "Coal" and float(u["plannedRetirement"]) <= 2040}, key=lambda x: x[1])
    ret_mw = sum(float(u["mw"]) for u in units if u["status"] == "operating" and u["plannedRetirement"] and u["fuel"] == "Coal" and float(u["plannedRetirement"]) <= 2040)
    S = POWER_SRC_GIPT
    return [
        {"topic": "transition", "check": "retirement", "item": "Coal plant retirement: report against units with a planned retirement year", "year": 2025, "unit": "",
         "report": "No retirement schedule; a study on ending coal plants' operating period early is being prepared, and existing plants are being retrofitted to extend their economic life",
         "reportRef": "SR 2025 p. 138, 260", "outside": f"{ret_mw:,.0f} MW of its operating coal units carry a planned retirement year by 2040: " + "; ".join(f"{p} ({y})" for p, y in ret),
         "outsideBasis": "GEM, planned retirement year on PLN's operating coal units", "source": S, "label": "differs",
         "reason": "GEM lists retirement years for named PLN coal units (from announced plans and the transition programme); the report gives no dates and mentions none of these units in connection with retirement (Ombilin appears only for ash reuse, p. 224)."},
        {"topic": "transition", "check": "added2025", "item": "Capacity added in 2025: renewable claim against PLN-owned units that started in 2025", "year": 2025, "unit": "",
         "report": "2,000 MW of renewable capacity added in 2025 (on target)", "reportRef": "SR 2025 p. 58",
         "outside": "PLN-owned units: " + "; ".join(f"{f} {v:,.0f} MW" for f, v in sorted(new25.items(), key=lambda x: -x[1]))
                    + f". All renewable units GEM lists as starting in 2025 in Indonesia, any owner: {nat25:,.0f} MW",
         "outsideBasis": "GEM, PLN-owned units with a 2025 start year", "source": S, "label": "outside_estimate",
         "reason": "Not like for like: the report's figure may include plants built by independent producers that sell to PLN, and small or rooftop solar GEM does not track. "
                   "What GEM shows is that the capacity PLN itself brought online in 2025 was mostly coal and gas, and that GEM sees far less new renewable capacity nationally than the 2,000 MW claimed."},
        {"topic": "transition", "check": "pipeline", "item": "Planned capacity (RUPTL 2025-2034) against projects GEM can identify for PLN", "year": 2025, "unit": "",
         "report": "About 42 GW renewable and 10.3 GW storage of 69.1 to 69.5 GW to 2034; 3.5 GW of coal in the first five years", "reportRef": "SR 2025 p. 22, 121; TNFD 2025 p. 51",
         "outside": f"PLN-held projects under construction or planned: renewable {sum(pl(f) for f in clean):,.0f} MW, gas and oil {pl('Gas and oil'):,.0f} MW, coal {pl('Coal'):,.0f} MW, nuclear {pl('Nuclear'):,.0f} MW",
         "outsideBasis": "GEM, units PLN holds a share in, construction to announced", "source": S, "label": "outside_estimate",
         "reason": "The plan covers the whole system, and most renewables in it are to be built by independent producers, so GEM's PLN projects are a subset. Most of PLN's own identified pipeline is gas."},
        {"topic": "transition", "check": "installed", "item": "Installed capacity against GEM's PLN-held units", "year": 2025, "unit": "",
         "report": "80,189 MW of PLN-owned plants", "reportRef": "SR 2025 p. 104",
         "outside": f"{sum(op(f) for f in pw):,.0f} MW operating, gross (coal {op('Coal'):,.0f}, gas and oil {op('Gas and oil'):,.0f}, hydro {op('Hydro'):,.0f}, bioenergy {op('Bioenergy'):,.0f})",
         "outsideBasis": "GEM, operating units PLN holds a share in", "source": S, "label": "outside_estimate",
         "reason": "GEM's units cover about 57% of the capacity PLN reports. The rest is likely diesel and small units GEM does not track, and plants GEM does not link to PLN's subsidiaries; not judged."},
    ]


POWER_SRC_GIPT = {"label": "Global Energy Monitor, Global Integrated Power Tracker (September 2026)", "url": "https://globalenergymonitor.org/projects/global-integrated-power-tracker/"}


def tonnes(raw, unit):
    """Emissions as printed -> tonnes CO2e. Handles 1.047.895,43 / 173,119.39 / 1,237.91 kt."""
    t = re.sub(r"[^\d.,]", "", str(raw).split("*")[0])
    if not t: return None
    if "," in t and "." in t: t = t.replace(",", "") if t.rfind(".") > t.rfind(",") else t.replace(".", "").replace(",", ".")
    elif "," in t: t = t.replace(",", "") if re.fullmatch(r"\d{1,3}(,\d{3})+", t) else t.replace(",", ".")
    elif t.count(".") > 1 or re.fullmatch(r"\d{1,3}\.\d{3}", t): t = t.replace(".", "")
    v = float(t); u = f"{unit} {raw}".lower()
    if re.search(r"\bkt|kilo|ribu", u): v *= 1e3
    elif re.search(r"\bmt\b|million|juta", u): v *= 1e6
    return v


def cells(run, t, ind):
    for b in run.get(t, {}).get("blocks", []):
        for r in b["rows"]:
            if r["id"] == ind: return r["years"]
    return {}


def note(t, check, year):
    return NOTES.get((t, check, year)) or NOTES.get((t, check, None))


# ---- satellite: land the report says it opened and reclaimed each year, against Sentinel-2 change inside the mine outlines
LAND_REPORTED = {   # per company, one entry per unit the report splits out: (opened ha, reclaimed ha) per year, None where not printed
    "ITMG": [{"ref": "SR 2025 p. 64", "years": {2023: (691.07, 630.40), 2024: (863.75, 551.28), 2025: (1283.31, 475.82)}}],
    "GEMS": [{"ref": "SR 2025 p. 154 (opened = growth in total disturbed area)", "years": {2024: (1069.00, 218.93), 2025: (1030.62, 177.72)}}],
    "BUMI": [{"group": "KPC", "mines": {"M0678"}, "ref": "SR 2025 p. 174", "years": {2025: (1310.30, 1277.29)}},
             {"group": "Arutmin", "mines": {"M0657", "M0659", "M0714", "M4181"}, "ref": "SR 2025 p. 174", "years": {2025: (202.96, 328.97)}}],
    "PTBA": [{"ref": "SR 2025 p. 124 (opened = growth in total disturbed area)", "years": {2024: (758.95, None), 2025: (419.95, None)}}],
    "AADI": [{"ref": "SR 2025 p. 12", "years": {2023: (None, 475.24), 2024: (None, 533.98), 2025: (None, 622.15)}}],
    "HRUM": [{"ref": "SR 2025 p. 23", "years": {2023: (None, 232.3), 2024: (None, 240.0), 2025: (None, 295.9)}}],
    "BYAN": [{"ref": "SR 2025 p. 21", "years": {2023: (None, 528.50), 2024: (None, 597.64), 2025: (None, 486.19)}}],
}
SAT_SRC = {"label": "Copernicus Sentinel-2 L2A (contains modified Copernicus Sentinel data); outlines from Tang and Werner (2023), Zenodo 7894216; oil palm from Descals et al. (2024), Zenodo 13379129",
           "url": "https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a"}


CROWDED, MIN_ISOLATED = 0.25, 0.9   # a site is isolated below CROWDED; a company is compared only if isolated sites carry MIN_ISOLATED of its GEM output


def isolated_share(t, sites):
    """Share of the company's operating GEM output at isolated measured sites."""
    ops = [m for m in json.loads(Path("lib/wgj/gem.json").read_text())["companies"].get(t, {}).get("mines", []) if m["status"] == "Operating"]
    tot = sum(m.get("production") or 0 for m in ops)
    iso = {m["id"] for s in sites if (s.get("crowded") or 0) < CROWDED for m in s["mines"]}
    return sum(m.get("production") or 0 for m in ops if m["id"] in iso) / tot if tot else 0.0


def land_rows(t):
    sat = Path("lib/satellite.json")
    if t not in LAND_REPORTED or not sat.exists(): return []
    every = [s for s in json.loads(sat.read_text())["sites"].values() if s["ticker"] == t]
    # footprint polygons carry no owner: where mines crowd together the outline takes in neighbours' land, so a company total is
    # set beside the report only when isolated sites carry nearly all of its output (none do as of Dec 2026)
    if isolated_share(t, every) < MIN_ISOLATED: return []
    rows = []
    for e in LAND_REPORTED[t]:
        sites = [s for s in every if not e.get("mines") or {m["id"] for m in s["mines"]} & e["mines"]]
        if not sites: continue
        g = e.get("group"); lab = f" ({g})" if g else ""
        masked = all(s.get("masked") for s in sites)
        for y, (opened, recl) in sorted(e["years"].items(), reverse=True):
            ys = [s["years"].get(str(y), {}) for s in sites]
            if not all(v.get("newlyBareHa") is not None for v in ys): continue
            nb, ng = sum(v["newlyBareHa"] for v in ys), sum(v["newlyGreenHa"] for v in ys)
            clear = min(v.get("clearShare", 0) for v in ys)
            crowd = max((s.get("crowded") or 0) for s in sites)
            base = (f"Sentinel-2, {len(sites)} mine outline{'s' if len(sites) > 1 else ''}, dry season {y - 1} to {y}; ground split with neighbouring mines by size"
                    + (f"; crowded district ({crowd:.0%} of the ground around one site went to other mines)" if crowd >= 0.5 else "")
                    + (f"; cloud left only {clear:.0%} of one outline measurable" if clear < 0.6 else ""))
            if opened is not None:
                rows.append({"topic": "transition", "check": "land_opened", "group": g, "satBare": nb, "satGreen": ng, "item": f"Land opened in the year against satellite: newly bare{lab}", "year": y, "unit": "ha",
                             "report": opened, "reportRef": e["ref"], "outside": nb, "outsideBasis": base, "source": SAT_SRC, "label": "outside_estimate",
                             "gap": round(100 * (opened - nb) / nb, 1) if nb else None,
                             "reason": "Cells that read as vegetated one dry season and bare the next. Land cleared of scrub or grass, or reopened after earlier reclamation, also counts; "
                                       "land opened outside the outline does not. A measure of change on the ground, not of the company's permit accounting, so no match is claimed."})
            if recl is not None:
                rows.append({"topic": "transition", "check": "land_greened", "group": g, "satBare": nb, "satGreen": ng, "item": f"Land reclaimed in the year against satellite: newly green{lab}", "year": y, "unit": "ha",
                             "report": recl, "reportRef": e["ref"], "outside": ng, "outsideBasis": base + ("; oil palm left out" if masked else ""), "source": SAT_SRC, "label": "outside_estimate",
                             "gap": round(100 * (recl - ng) / ng, 1) if ng else None,
                             "reason": "Cells that read as bare one dry season and vegetated the next. Replanting takes one to three years to show from space, so this lags what the report counts as reclaimed; "
                                       + ("land inside the 2021 oil-palm map is left out, so plantation replanting does not count, though natural regrowth on idle ground still does. "
                                          if masked else "natural regrowth on idle ground and oil-palm replanting inside the outline also count, so this runs high. ")
                                       + "Shown beside the report, not judged against it."})
    return rows


def main():
    run = json.loads(RUN.read_text()); gem = json.loads(GEM.read_text())["companies"]
    gold = {(g["ticker"], g["id"], str(g["fy"])): g for g in json.loads(GOLD.read_text())["items"]}
    prod = {r["GEM Mine ID"]: r for r in csv.DictReader(PROD.open())}
    mines = {r["GEM Mine ID"]: r for r in csv.DictReader(MINES.open())}
    wgj = json.loads(WGJ.read_text())
    tr = json.loads(TRACE.read_text()); TR_SRC = tr["source"]
    tx = json.loads(Path("lib/tx/run.json").read_text())
    out = {}
    # ---- banks: their own coal policy against GEM's coal-plant finance record (banks with a page here)
    pol = json.loads(Path("taxonomy/green-financing/coal_policies.json").read_text())["banks"]
    fin = {b["name"]: b for b in json.loads(Path("lib/power.json").read_text())["finance"]["banks"]}
    FIN_SRC = {"label": "Global Energy Monitor, Global Coal Project Finance Tracker (August 2026)", "url": "https://globalenergymonitor.org/projects/global-coal-project-finance-tracker/"}
    gpf = json.loads(Path("lib/gpf/analysis.json").read_text())
    for name, p_ in pol.items():
        if p_["ticker"] not in gpf: continue
        b = fin.get(name, {"deals": []}); recent = [d for d in b["deals"] if (d["year"] or 0) >= 2021]
        listing = "; ".join(f"{d['plant']} ({d['year']}{', captive ' + d['captive'] if d['captive'] else ''})" for d in recent) or "none"
        exit_ = p_["kind"] == "exit"
        out[p_["ticker"]] = [{"topic": "green-project-financing", "check": "coal_policy", "item": "Coal policy against coal-plant finance closed since 2021",
                              "year": None, "unit": "", "report": p_["says"], "reportRef": p_["report"], "outside": f"{len(recent)} deal{'s' if len(recent) != 1 else ''}: {listing}",
                              "outsideBasis": "GEM, loans and equity on Indonesian coal plants", "source": FIN_SRC,
                              "label": "differs" if exit_ and recent else "outside_estimate",
                              "reason": ("The bank says it stopped financing coal plants, yet GEM records deals after that." if exit_ and recent else
                                         "The policy sets conditions rather than an exit, so these deals do not contradict it; most are captive plants for smelters, which the policy's PLN-focused terms do not address." if p_["kind"] == "conditions" and recent else
                                         "No coal-plant deal recorded since 2021.")}]
    for t, g in gem.items():
        rows = []
        cons = [m for m in g["mines"] if m["share"] != "unknown" and m["share"] >= 0.5 and str(m["status"]).lower() == "operating"]

        # ---- coal production
        rep = cells(run, t, "OP01")
        for y in YEARS:
            c = rep.get(y)
            r_v = num(c["value"], c.get("unit")) if c and c.get("state") == "ok" else None
            gd = gold.get((t, "OP01", y))
            if gd and gd["value"] is not None: r_v = gd["value"] / (1e6 if gd.get("unit") == "t" else 1)
            # GEM output per consolidated mine for the year (historic sheet, else the tracker's latest figure when it is for
            # that year); compared only when mines without a figure make up at most 10% of the company's GEM output
            got, miss_w, tot_w = 0.0, 0.0, 0.0
            for m in cons:
                h = prod.get(m["id"], {}).get(f"Coal Output (Annual, Mt) {y}")
                mm = mines[m["id"]]; latest = float(mm["Production (Mtpa)"]) if mm["Production (Mtpa)"] not in ("", None) else 0.0
                if h in (None, "", "-") and mm["Year of Production"] not in ("", None) and str(int(float(mm["Year of Production"]))) == y: h = latest
                w = latest; tot_w += w
                if h in (None, "", "-"): miss_w += w
                else: got += float(h)
            g_v = got if cons and got and tot_w and miss_w / tot_w <= 0.10 else None
            if r_v is None and g_v is None: continue
            row = {"topic": "climate-emissions", "check": "production", "item": "Coal production", "year": int(y), "unit": "Mt",
                   "report": round(r_v, 2) if r_v is not None else None, "reportRef": c.get("ref") if c else None,
                   "outside": round(g_v, 2) if g_v is not None else None, "outsideBasis": f"GEM, {len(cons)} mine{'s' if len(cons) != 1 else ''} held 50% or more",
                   "source": GEM_SRC}
            if t in CONTRACTORS:
                row.update(label="pending", reason="Contractor: the volume reported is moved for clients, so GEM's mine output is not comparable.", outside=None)
            elif r_v is None: row.update(label="pending", reason="The report's figure for this year is not read.")
            elif g_v is None: row.update(label="pending", reason="GEM has no output for this year for mines making more than 10% of the company's coal.")
            else:
                d = abs(r_v - g_v) / max(r_v, g_v)
                row.update(label="checked" if d <= 0.05 else "differs", gap=round(100 * (r_v - g_v) / g_v, 1),
                           reason=None if d <= 0.05 else (note(t, "production", int(y)) or (gd and gd.get("verdict") == "break" and gd.get("note")) or None))
            rows.append(row)

        # ---- fugitive methane: GEM estimate for consolidated mines against the report's EM10
        # GEM gives this column in million tonnes CO2e
        g_m = 1e6 * sum(float(mines[m["id"]]["CMM Emissions (CO2e 100 years)"] or 0) for m in cons if mines[m["id"]]["CMM Emissions (CO2e 100 years)"] not in ("", None))
        em = cells(run, t, "EM10"); y_m = max([y for y in YEARS if em.get(y, {}).get("state") == "ok"], default=None)
        if g_m or y_m:
            r_m = tonnes(em[y_m]["value"], em[y_m].get("unit")) if y_m else None
            row = {"topic": "climate-emissions", "check": "methane", "item": "Fugitive methane", "year": int(y_m) if y_m else None, "unit": "tCO2e",
                   "report": round(r_m) if r_m else None, "reportRef": em[y_m].get("ref") if y_m else None,
                   "outside": round(g_m) if g_m else None, "outsideBasis": "GEM estimate, 100-year warming potential, consolidated mines", "source": GEM_SRC}
            if r_m and g_m:
                d = abs(r_m - g_m) / max(r_m, g_m)
                row.update(label="checked" if d <= 0.25 else "outside_estimate", gap=round(100 * (r_m - g_m) / g_m, 1),
                           reason=None if d <= 0.25 else "GEM's figure is an emission-factor estimate; differences beyond 25% are shown, not judged.")
            else:
                row.update(label="outside_estimate", reason="The report does not disclose fugitive methane; GEM's estimate is the only figure." if g_m and not r_m else "GEM has no estimate for these mines.")
            rows.append(row)

        # ---- workforce: report employees plus contractors against GEM's mine workforce
        a = wgj.get(t)
        if a and g["operating"]:
            ch = next((c for c in a["charts"] if c["id"] == "gem_workforce"), None)
            if ch:
                xs = dict(zip(ch["x"], ch["series"][0]["values"]))
                rep_w = sum(v for k, v in xs.items() if "report" in k)
                g_w = g["workforceGross"]
                ratio = max(rep_w, g_w) / min(rep_w, g_w) if rep_w and g_w else None
                rows.append({"topic": "workers-green-jobs", "check": "workforce", "item": "Workers (employees and contractor workers)", "year": a["years"][1], "unit": "people",
                             "report": round(rep_w) if rep_w else None, "outside": g_w, "outsideBasis": f"GEM, {g['operating']} operating mines, {g['workforceEstimated']} modelled",
                             "source": GEM_SRC, "label": "differs" if ratio and ratio > 2 else "outside_estimate",
                             "reason": note(t, "workforce", None) or ("Not like for like: the report covers the whole group, GEM covers mine sites and is partly modelled." if ratio and ratio > 2 else "Within a factor of two; not like for like, so no match is claimed.")})

        # ---- designed, not yet available
        # ---- Climate TRACE (independent, asset-level, mostly modelled): fugitive methane and Scope 1
        tc = tr["companies"].get(t, {})
        tm, tp = tc.get("mines", {}), tc.get("plants", {})
        if tm.get("consolidated") and t not in CONTRACTORS:
            em = cells(run, t, "EM10"); y_m = max([y for y in YEARS if em.get(y, {}).get("state") == "ok" and y in tm["consolidatedByYear"]], default=None)
            y = y_m or "2025"; t_m = tm["consolidatedByYear"][y]
            r_m = tonnes(em[y_m]["value"], em[y_m].get("unit")) if y_m else None
            row = {"topic": "climate-emissions", "check": "methane_trace", "item": "Fugitive methane against Climate TRACE", "year": int(y), "unit": "tCO2e",
                   "report": round(r_m) if r_m else None, "reportRef": em[y_m].get("ref") if y_m else None, "outside": t_m,
                   "outsideBasis": f"Climate TRACE, {tm['consolidated']} mine{'s' if tm['consolidated'] != 1 else ''} held 50% or more, 100-year warming potential", "source": TR_SRC}
            if r_m:
                d = abs(r_m - t_m) / max(r_m, t_m)
                row.update(label="checked" if d <= 0.25 else "outside_estimate", gap=round(100 * (r_m - t_m) / t_m, 1),
                           reason=None if d <= 0.25 else "Climate TRACE's mine figure is modelled; differences beyond 25% are shown, not judged.")
            else:
                row.update(label="outside_estimate", reason="The report does not disclose fugitive methane; Climate TRACE's estimate is shown beside GEM's.")
            rows.append(row)
        if (tm.get("consolidated") or tp.get("consolidated")) and t not in CONTRACTORS:
            e1 = cells(run, t, "EM01"); y1 = max([y for y in YEARS if e1.get(y, {}).get("state") == "ok"], default=None)
            y = y1 or "2025"; t_1 = tm.get("consolidatedByYear", {}).get(y, 0) + tp.get("consolidatedByYear", {}).get(y, 0)
            r_1 = tonnes(e1[y1]["value"], e1[y1].get("unit")) if y1 else None
            row = {"topic": "climate-emissions", "check": "scope1", "item": "Scope 1 emissions against Climate TRACE", "year": int(y), "unit": "tCO2e",
                   "report": round(r_1) if r_1 else None, "reportRef": e1[y1].get("ref") if y1 else None, "outside": t_1,
                   "outsideBasis": f"Climate TRACE, mines ({tm.get('consolidated', 0)}) and power plants ({tp.get('consolidated', 0)}) held 50% or more", "source": TR_SRC,
                   "label": "outside_estimate"}
            if r_1 and t_1:
                row["gap"] = round(100 * (r_1 - t_1) / t_1, 1)
                row["reason"] = ("Climate TRACE covers only mine methane and power plants, so a full Scope 1 should be at least its figure. The report is lower, which usually means "
                                 "fugitive methane is left out or estimated with a lower factor; Climate TRACE's mine figure is modelled, so this is shown, not judged."
                                 if r_1 < t_1 else "The report is above Climate TRACE's partial figure, as a full Scope 1 should be; not like for like, so no match is claimed.")
            else:
                row["reason"] = "The report does not disclose Scope 1; Climate TRACE's partial figure is the only one." if t_1 else "Climate TRACE has no figure for this year."
            rows.append(row)
        if t in PROPOSED:
            lab, said, ref, gem_s, why = PROPOSED[t]
            rows.append({"topic": "transition", "check": "proposed", "item": "New coal mines GEM lists as proposed: in the report?", "year": 2025, "unit": "",
                         "report": said, "reportRef": ref, "outside": gem_s, "outsideBasis": "GEM, proposed mines the company holds", "source": GEM_SRC, "label": lab, "reason": why})
        if t in CAPTIVE:
            lab, said, ref, gem_s, why = CAPTIVE[t]
            rows.append({"topic": "transition", "check": "captive", "item": "Coal plant powering its smelter: disclosed?", "year": 2025, "unit": "",
                         "report": said, "reportRef": ref, "outside": gem_s, "outsideBasis": "GEM, captive coal units the company holds a share in",
                         "source": POWER_SRC, "label": lab, "reason": why})
        # ---- licence end against a published closure plan (transition reading X01)
        h = 2031
        op_m = [m for m in g["mines"] if str(m["status"]).lower() == "operating" and m.get("workforce")]
        end = [m for m in op_m if m.get("closingYear") and m["closingYear"] <= h]
        if op_m and t not in CONTRACTORS:
            w_all, w_end = sum(m["workforce"] for m in op_m), sum(m["workforce"] for m in end)
            x01 = next((r.get("statement") or {} for b in tx.get(t, {}).get("blocks", []) for r in b["rows"] if r["id"] == "X01"), {})
            plan = x01.get("state") == "ok" and str(x01.get("answer", "")).strip().upper() not in ("", "N", "NO", "NOT STATED", "NONE")
            if w_end:
                said, ref = CLOSURE.get(t, ("Closure plan published" if plan else "No closure plan found", x01.get("ref") if plan else None))
                rows.append({"topic": "transition", "check": "closure", "item": f"Licence ends by {h}: closure plan with dates and for workers published?", "year": None, "unit": "workers",
                             "report": said, "reportRef": ref,
                             "outside": w_end, "outsideBasis": f"GEM: {w_end:,} of {w_all:,} workers at mines whose licence ends by {h} ({', '.join(str(y) for y in sorted({m['closingYear'] for m in end}))})",
                             "source": GEM_SRC, "label": "outside_estimate" if t in CLOSURE else ("checked" if plan else "differs"),
                             "reason": ("Read against the report's pages. Closure obligations are mentioned, as the law requires, but no plan with dates or provisions for the workers at these mines is published. "
                                        "GEM's closing year is usually the licence or contract end and licences are often extended, so this shows a disclosure gap, not a closure.") if t in CLOSURE else
                                       (None if plan else "The transition reading found no closure plan in the report (not yet page-checked). GEM's closing year is usually the licence or contract end and licences are often extended; the gap is the missing plan, not a closure.")})
        rows += land_rows(t)
        rows.append({"topic": "climate-emissions", "check": "coverage", "item": "Mines covered by the report", "label": "pending",
                     "reason": f"GEM lists {g['operating']} operating mine{'s' if g['operating'] != 1 else ''}; the report's own list of mines is not read yet.", "outside": g["operating"]})
        order = {"differs": 0, "checked": 1, "outside_estimate": 2, "pending": 3}
        rows.sort(key=lambda r: (order[r["label"]], r["item"], -(r.get("year") or 0)))
        out[t] = rows
        lab = {k: sum(r["label"] == k for r in rows) for k in order}
        print(f"{t}: {lab}")
    # ---- PLN: no mines; Scope 1 against Climate TRACE's figure for the power plants it consolidates
    for t in ("PLN",):
        tp = tr["companies"].get(t, {}).get("plants", {})
        e1 = cells(run, t, "EM01"); y1 = max([y for y in YEARS if e1.get(y, {}).get("state") == "ok"], default=None)
        if not (tp.get("consolidated") and y1): continue
        r_1, t_1 = tonnes(e1[y1]["value"], e1[y1].get("unit")), tp["consolidatedByYear"].get(y1, 0)
        out[t] = pln_checks() + [{"topic": "climate-emissions", "check": "scope1", "item": "Scope 1 emissions against Climate TRACE", "year": int(y1), "unit": "tCO2e",
                   "report": round(r_1), "reportRef": e1[y1].get("ref"), "outside": t_1, "gap": round(100 * (r_1 - t_1) / t_1, 1),
                   "outsideBasis": f"Climate TRACE, {tp['consolidated']} power plants held 50% or more", "source": TR_SRC, "label": "outside_estimate",
                   "reason": "Climate TRACE covers the coal, gas and oil plants it can match to PLN through GEM ownership; PLN's Scope 1 also covers diesel units and plants "
                             "GEM does not attribute to it, so the report is expected to be higher. Not like for like, so no match is claimed."}]
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
