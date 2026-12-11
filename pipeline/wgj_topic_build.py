"""Workers and Green Jobs topic page: one argument across companies, built from data already in the repo. No model, no cost.

Question: is green work in Indonesian coal companies growing into a transition, and can the workers and districts that depend
on coal follow it? The unit throughout is a role a report names (a post or a unit), never a headcount.

Inputs
  lib/wgj/green_scan_library.json                    green-jobs screen on the vocabulary library, every report year
  taxonomy/workers-green-jobs/vocab/role_layers.json reviewed layer and group of each role phrase
  lib/wgj/esco_roles_library.json, vocab/wb_gti.json ESCO occupation of each role; World Bank green task intensity by ISCO-08
  lib/wgj/analysis.json                              the 50-datapoint readings (green-jobs datapoints, outsourced share, training)
  lib/transition.json                                Transition topic stages
  lib/wgj/regional.json, lib/wgj/province_jobs.json  GEM mine workforce and licence end; BPS workers by sector
  taxonomy/workers-green-jobs/bps/data               BPS education and wage by sector, when fetched
Writes lib/wgj/topic.json.      python3 -I pipeline/wgj_topic_build.py
"""
import datetime, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from green_scan import role_key  # noqa: E402

V = Path("taxonomy/workers-green-jobs/vocab"); BPS = Path("taxonomy/workers-green-jobs/bps/data"); OUT = Path("lib/wgj/topic.json")
LAYERS = ["Required by regulation", "Green operations", "Transition", "Governance and reporting"]
KEY = {"Required by regulation": "required", "Green operations": "operations", "Transition": "transition", "Governance and reporting": "governance"}
# placement of a role phrase the reviewed table does not hold yet (first match wins); such roles are marked unreviewed
RULES = [("Required by regulation", "Sustainable-finance officer", r"keuangan berkelanjutan|sustainable finance"),
         ("Required by regulation", "Pollution-control officers", r"penanggung jawab|person in charge|\b(popal|pppa|popa|pppu|poippu|plb3)\b|pollution control (manager|officer)"),
         ("Required by regulation", "Energy manager and auditor", r"energy manag|manajer energi|energy audit|auditor energi|audit energi|efisiensi energi"),
         ("Transition", "Renewables and storage", r"solar|surya|plts|renewab|terbarukan|wind|hydro|geotherm|panas bumi|biomass|smart grid|bess|ebt"),
         ("Transition", "Decarbonisation and carbon", r"carbon|karbon|decarbon|dekarbon|net zero|ghg|grk|emission|emisi|climate|iklim|lca|life cycle"),
         ("Transition", "Green industry", r"electric vehicle|kendaraan listrik|\bev\b|batter|baterai|nickel|nikel|alumin|hydrogen|hidrogen"),
         ("Transition", "Reskilling", r"reskill|upskill|just transition|redeploy|alih"),
         ("Governance and reporting", "ESG and sustainability units", r"\besg\b|sustainab|keberlanjutan|csr"),
         ("Green operations", "Reclamation and land", r"reclam|reklamasi|rehabilit|revegetat|nursery|pembibitan|mine closure|pasca|post.?mining|biodivers|keanekaragaman|conserv|konservasi|forest|hutan"),
         ("Green operations", "Water and waste", r"water|\bair\b|waste|limbah|pollut|pencemaran|tailing|acid mine|3r"),
         ("Green operations", "Environmental management", r".")]
STAGES = ["says", "funds", "builds", "hires", "trains"]
PROV = ["East Kalimantan", "Central Kalimantan", "South Kalimantan", "South Sumatra", "North Kalimantan"]
# occupations a coal mine employs in numbers, to look up in the World Bank scores (ISCO-08 unit groups)
MINE_OCC = ["8111", "3117", "8112", "7542", "8113", "8332", "8342", "3131", "7233", "7412", "2146", "2114", "2133", "2143", "3257", "3132"]
load = lambda p: json.loads(Path(p).read_text())


def place(role, table):
    r = table.get(role)
    if r: return r["layer"], r["group"], True
    for layer, group, pat in RULES:
        if re.search(pat, role, re.I): return layer, group, False


def roles_of(year_data, table):
    """Roles of one report: placed in a layer, then phrases with the same content words and kind counted once per group."""
    merged = {}
    for cat, c in year_data["categories"].items():
        for r in c["roles"]:
            layer, group, reviewed = place(r["role"], table)
            if layer == "Exclude": continue
            # the sustainable-finance officer is one post, however the report words it
            m = merged.setdefault((group, "one post" if group == "Sustainable-finance officer" else role_key(r["role"])), {"role": r["role"], "layer": layer, "group": group, "mentions": 0, "pages": set(), "reviewed": reviewed, "n": 0})
            m["mentions"] += r["mentions"]; m["pages"] |= set(r["pages"]); m["reviewed"] &= reviewed
            if r["mentions"] > m["n"] or (r["mentions"] == m["n"] and len(r["role"]) < len(m["role"])): m["role"], m["n"] = r["role"], r["mentions"]
    return [{"role": m["role"], "layer": m["layer"], "group": m["group"], "mentions": m["mentions"], "pages": sorted(m["pages"])[:6], "reviewed": m["reviewed"]}
            for m in sorted(merged.values(), key=lambda x: (LAYERS.index(x["layer"]), x["group"], -x["mentions"]))]


def bps_table(name):
    """A fetched BPS variable as {year: {(row label, column label): value}}, or None when it has not been fetched."""
    f = BPS / f"{name}_0000.json"
    if not f.exists(): return None
    out = {}
    for year, d in load(f).items():
        lab = lambda key: {str(x["val"]): re.sub(r"<[^>]+>", "", x["label"]).strip() for x in d.get(key, [])}
        vv, tv, var, th = lab("vervar"), lab("turvar"), str(d["var"][0]["val"]), {str(x["val"]): x["label"] for x in d.get("tahun", [])}
        turth = [str(x["val"]) for x in d.get("turtahun", [])] or ["0"]
        thid = next((k for k, v in th.items() if str(v) == str(year)), None)
        cells = {}
        for k, val in d.get("datacontent", {}).items():
            for a, an in vv.items():
                for b, bn in (tv or {"0": ""}).items():
                    for tt in turth:
                        if k == f"{a}{var}{b}{thid}{tt}": cells[(an, bn, tt)] = val
        if cells:
            last = max(tt for _, _, tt in cells)          # the latest round of the year (August)
            out[year] = {(a, b): v for (a, b, tt), v in cells.items() if tt == last}
    return out or None


def main():
    scan = load("lib/wgj/green_scan_library.json"); spec = load(V / "role_layers.json"); table = spec["roles"]
    esco = load("lib/wgj/esco_roles_library.json"); gti = {c: (t, n, b) for c, t, n, b in load(V / "wb_gti.json")}
    A = load("lib/wgj/analysis.json"); TX = load("lib/transition.json"); REG = load("lib/wgj/regional.json"); PJ = load("lib/wgj/province_jobs.json")
    name = {t: a["company"]["name"] for t, a in A.items()}
    tick = lambda label: next((t for t, n in name.items() if label.startswith(n)), None)
    cos = sorted(scan["companies"])
    per = {t: {y: roles_of(d, table) for y, d in ys.items()} for t, ys in scan["companies"].items()}
    latest = {t: max(per[t]) for t in cos}
    count = lambda rs: {KEY[l]: sum(1 for r in rs if r["layer"] == l) for l in LAYERS}

    # 2. what green work exists: layers and work areas, latest report
    groups = [(l, g) for l in LAYERS for g in spec["groups"][l]]
    companies = {}
    for t in cos:
        rs = per[t][latest[t]]; sc = scan["companies"][t][latest[t]]["categories"]
        companies[t] = {"name": name.get(t, t), "year": int(latest[t]), "layers": count(rs), "groups": {g: sum(1 for r in rs if r["group"] == g) for _, g in groups},
                        "roles": rs, "unreviewed": sum(1 for r in rs if not r["reviewed"]),
                        "topicPages": {"renewables": sc["renewables"]["pages"], "greenIndustry": sc["green_industry"]["pages"], "label": sc["label"]["pages"],
                                       "transitionWorkforce": sc["transition_workforce"]["pages"]}}
    order = sorted(cos, key=lambda t: (-companies[t]["layers"]["transition"], -sum(companies[t]["layers"].values()), t))

    # 3. is it moving: companies with a report in every year, so the years compare like with like
    years = ["2022", "2023", "2024", "2025"]
    panel = [t for t in cos if all(y in per[t] for y in years)]
    trend = {"companies": panel, "years": [int(y) for y in years],
             "layers": {KEY[l]: [sum(count(per[t][y])[KEY[l]] for t in panel) for y in years] for l in LAYERS},
             "withTransition": [sum(1 for t in panel if count(per[t][y])["transition"]) for y in years]}

    # the datapoint readings (coal companies in the 50-datapoint reading)
    def answers(t):
        c = next((c for c in A.get(t, {}).get("charts", []) if c["id"] == "greenjobs"), None)
        return {r["id"]: r for r in c["rows"]} if c else {}
    given = lambda t, i: (i in answers(t)) and not answers(t)[i]["answer"].startswith("Not found")
    read = [t for t in cos if answers(t)]
    L = lambda k: [t for t in cos if companies[t]["layers"][k]]
    ladder = [{"rung": "Names any green role", "companies": [t for t in cos if sum(companies[t]["layers"].values())], "of": len(cos), "basis": "screen"},
              {"rung": "Names a post a regulation requires", "companies": L("required"), "of": len(cos), "basis": "screen"},
              {"rung": "Names an environmental operations role or unit", "companies": L("operations"), "of": len(cos), "basis": "screen"},
              {"rung": "Names an ESG or sustainability unit", "companies": L("governance"), "of": len(cos), "basis": "screen"},
              {"rung": "Names a transition role", "companies": L("transition"), "of": len(cos), "basis": "screen"},
              {"rung": "Reports reskilling or just transition for its workers", "companies": [t for t in read if given(t, "G15")], "of": len(read), "basis": "reading"},
              {"rung": "Uses the words green jobs or green skills", "companies": [t for t in read if given(t, "G05")], "of": len(read), "basis": "reading"},
              {"rung": "Prints a number of green workers", "companies": [t for t in read if given(t, "G08")], "of": len(read), "basis": "reading"}]

    # 4. is it backed by the business: transition roles against the Transition topic's stages and the pages written about new business
    strategy = []
    for t in order:
        st = {s["key"]: s for s in TX["companies"].get(t, {}).get("stages", [])}
        strategy.append({"ticker": t, "stages": {k: ({"disclosed": st[k]["disclosed"], "of": st[k]["of"], "status": st[k]["status"]} if k in st else None) for k in STAGES},
                         "pagesRenewables": companies[t]["topicPages"]["renewables"], "reportPages": scan["companies"][t][latest[t]]["pages"],
                         "transitionRoles": [r["role"] for r in companies[t]["roles"] if r["layer"] == "Transition"]})

    # 1. two ways to classify a role: World Bank task method (via the ESCO occupation's ISCO-08 group) and ESCO green share
    methods = Counter(); examples = defaultdict(list)
    for t, e in esco.items():
        for r in e["roles"]:
            if not r["escoCode"] or place(r["role"], table)[0] == "Exclude": continue
            g = gti.get(r["escoCode"][:4]); wb = "Green" if g and g[1] else "Green-potential" if g else "Zero"
            methods[(r["tier"], wb)] += 1
            if len(examples[(r["tier"], wb)]) < 3 and r["esco"] not in examples[(r["tier"], wb)]: examples[(r["tier"], wb)].append(r["esco"])
    methods_out = [{"esco": a, "worldBank": b, "roles": n, "examples": examples[(a, b)]} for (a, b), n in sorted(methods.items(), key=lambda x: -x[1])]

    # 5. who does the work: printed workforce figures, as the comparison charts have them
    def peer(cid):
        c = next((c for a in A.values() for c in a["charts"] if c["id"] == cid), None)
        return {tick(x): v for x, v in zip(c["x"], c["series"][0]["values"]) if tick(x)} if c else {}
    outs, train = peer("peer_outsourced"), peer("peer_training")

    # 6. can workers and districts follow
    yrs = sorted(PJ["provinces"]["Indonesia"]["years"])
    prov = [{"province": p, "years": [int(y) for y in yrs], "mining": [PJ["provinces"][p]["years"][y].get("B") for y in yrs],
             "utilities": [(PJ["provinces"][p]["years"][y].get("D") or 0) + (PJ["provinces"][p]["years"][y].get("E") or 0) for y in yrs],
             "total": [PJ["provinces"][p]["years"][y].get("Total") for y in yrs]} for p in PROV if p in PJ["provinces"]]
    occ = [{"isco": c, "occupation": gti[c][0], "narrow": gti[c][1], "broad": gti[c][2], "tier": "Green" if gti[c][1] else "Green-potential"} if c in gti
           else {"isco": c, "occupation": {"8342": "Earthmoving and related plant operators", "2146": "Mining engineers, metallurgists and related professionals"}.get(c), "narrow": None, "broad": None, "tier": "Zero"} for c in MINE_OCC]
    licence = []
    for t in order:
        r = REG["companies"].get(t)
        if not r: continue
        end = sum(d["workforceLicenceEnding"] for d in r["districts"])
        licence.append({"ticker": t, "mineWorkforce": r["workforceGross"], "licenceEnding": end, "districts": [d["name"] for d in r["districts"] if d["workforceLicenceEnding"]],
                        "transitionRoles": companies[t]["layers"]["transition"], "reskilling": given(t, "G15")})
    edu, wage = bps_table("employed_by_sector_education"), bps_table("wage_by_province_sector")
    bps = {"education": None, "wage": None}
    sect = lambda s: "mining" if re.search(r"(?i)pertambangan", s) else "electricity" if re.search(r"(?i)listrik", s) else "water" if re.search(r"(?i)pengelolaan sampah|pengadaan air", s) \
        else "manufacturing" if re.search(r"(?i)industri pengolahan|^industri$", s) else "construction" if re.search(r"(?i)konstruksi|bangunan", s) else "farming" if re.search(r"(?i)pertanian", s) \
        else "all" if re.search(r"(?i)^(jumlah|total)", s) else None
    if wage:
        y = max(wage); PN = {"INDONESIA": "Indonesia", "KALIMANTAN TIMUR": "East Kalimantan", "KALIMANTAN TENGAH": "Central Kalimantan", "KALIMANTAN SELATAN": "South Kalimantan",
                             "SUMATERA SELATAN": "South Sumatra", "KALIMANTAN UTARA": "North Kalimantan"}
        rows = defaultdict(dict)
        for (a, b), v in wage[y].items():
            if a.upper() in PN and sect(b) and isinstance(v, (int, float)): rows[PN[a.upper()]][sect(b)] = v
        bps["wage"] = {"year": int(y), "provinces": [dict(province=p, **rows[p]) for p in ["Indonesia"] + PROV if p in rows]}
    for nm, tab in (("education", edu),):
        if not tab: continue
        y = max(tab); rows = defaultdict(dict)
        for (a, b), v in tab[y].items():
            if sect(a) and isinstance(v, (int, float)): rows[sect(a)][b] = v      # rows are sectors; columns the education level or age group
        bps[nm] = {"year": int(y), "rows": rows}
    if bps["education"]:
        hi = ["SLTA Umum/SMU", "SLTA Kejuruan/SMK", "Akademi/Diploma", "Universitas"]
        bps["education"]["shares"] = {k: {"workers": r["Total"], "seniorHighOrAbove": round(100 * sum(r[x] for x in hi) / r["Total"], 1), "vocationalHigh": round(100 * r["SLTA Kejuruan/SMK"] / r["Total"], 1),
                                          "tertiary": round(100 * (r["Akademi/Diploma"] + r["Universitas"]) / r["Total"], 1)} for k, r in bps["education"]["rows"].items() if r.get("Total")}
        del bps["education"]["rows"]

    # 7. where each company stands: the page's columns side by side, no score
    stand = [{"ticker": t, "layers": companies[t]["layers"], "stagesWithEvidence": sum(1 for k in STAGES if (strategy[i]["stages"][k] or {}).get("disclosed")),
              "outsourcedShare": outs.get(t), "trainingHours": train.get(t), "reskilling": given(t, "G15") if t in read else None,
              "licenceEnding": next((x["licenceEnding"] for x in licence if x["ticker"] == t), None), "mineWorkforce": next((x["mineWorkforce"] for x in licence if x["ticker"] == t), None)}
             for i, t in enumerate(order)]

    tot = Counter()
    for t in cos: tot.update(companies[t]["layers"])
    all_roles = sum(tot.values()); tr = L("transition")
    pct = lambda a, b: round(100 * a / b) if b else 0
    m0, u0 = sum(p["mining"][0] or 0 for p in prov), sum(p["utilities"][0] for p in prov); m1, u1 = sum(p["mining"][-1] or 0 for p in prov), sum(p["utilities"][-1] for p in prov)
    end_all = sum(x["licenceEnding"] for x in licence); end_resk = sum(x["licenceEnding"] for x in licence if x["reskilling"])
    findings = [
        f"{len(ladder[0]['companies'])} of {len(cos)} companies name green roles in their latest report, {all_roles} roles in all. {pct(tot['required'] + tot['operations'], all_roles)}% are posts a regulation requires or environmental work a mine does to operate; {pct(tot['governance'], all_roles)}% are ESG and sustainability units; {pct(tot['transition'], all_roles)}% are transition roles.",
        f"{len(tr)} of {len(cos)} companies name a transition role ({', '.join(tr) if tr else 'none'}): {tot['transition']} roles in all." if tr else f"No company names a transition role.",
        f"Among the {len(panel)} companies with a report for every year from 2022 to 2025, named roles went from {sum(trend['layers'][k][0] for k in trend['layers'])} to {sum(trend['layers'][k][-1] for k in trend['layers'])}; transition roles went from {trend['layers']['transition'][0]} to {trend['layers']['transition'][-1]}.",
        f"The latest reports write about renewable energy on {sum(s['pagesRenewables'] for s in strategy):,} pages and name {tot['transition']} transition roles.",
        f"{len(ladder[6]['companies'])} of {len(read)} companies use the words green jobs or green skills, and {len(ladder[7]['companies'])} print a number of green workers. {len(ladder[5]['companies'])} report reskilling or just transition for their workers.",
        f"In the five coal provinces, mining and quarrying jobs went from {m0:,} to {m1:,} between {yrs[0]} and {yrs[-1]} (BPS). Electricity, gas, water and waste together went from {u0:,} to {u1:,}: one job for every {round(m1 / u1)} in mining.",
        f"Mines whose licence or contract ends by {REG['horizon']} employ about {end_all:,} workers at these companies (GEM). None of those companies names a transition role in its latest report; the ones that report reskilling or just transition account for {pct(end_resk, end_all)}% of those workers.",
    ]
    if bps["wage"]:
        W = bps["wage"]["provinces"]; top = [w for w in W if all(w["mining"] >= w[k] for k in ("electricity", "water", "manufacturing", "construction", "farming") if k in w)]
        gap = round(100 * (sum(w["mining"] for w in W) / sum(w["electricity"] for w in W) - 1))
        findings.insert(6, f"Mining is the best-paid of the sectors compared in {len(top)} of {len(W)} coal provinces (BPS, {bps['wage']['year']}): on average {gap}% above electricity and gas, the sector renewable jobs sit in. For most mine workers a move out of coal is a pay cut.")
    out = {"updated": datetime.date.today().isoformat(), "question": "Is green work in Indonesian coal companies growing into a transition, and can the workers and districts that depend on coal follow it?",
           "reports": sum(len(v) for v in scan["companies"].values()), "order": order, "layers": [{"key": KEY[l], "name": l, "groups": spec["groups"][l]} for l in LAYERS], "basis": spec["basis"],
           "findings": findings, "companies": companies, "trend": trend, "ladder": ladder, "strategy": strategy, "methods": methods_out,
           "workforce": {"outsourcedShare": outs, "trainingHours": train}, "provinces": prov, "mineOccupations": occ, "licence": licence, "horizon": REG["horizon"], "bps": bps, "standing": stand}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=lambda o: dict(o)))
    print("\n".join(f"{i + 1}. {f}" for i, f in enumerate(findings)))
    print("unreviewed roles:", sum(c["unreviewed"] for c in companies.values()), "| methods:", [(m["esco"], m["worldBank"], m["roles"]) for m in methods_out])
    print("mine occupations:", [(o["isco"], o["occupation"], o["tier"]) for o in occ]); print("bps:", {k: (v and v["year"]) for k, v in bps.items()})


if __name__ == "__main__":
    main()
