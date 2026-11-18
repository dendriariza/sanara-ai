"""Climate and Emissions: the analysis layer. One calculation, several views.

Same contract as gpf_analysis.py: every chart is built once from the primary figures the run chose; a lens (investor,
sustainability, disclosure) only changes which series are emphasised, the numbered marks and the sentence under the chart.
Marks state what the reports print. The one figure that is not printed by the company, the estimate of emissions from burning
the coal it sold, is labelled as SANARA's calculation wherever it appears and is never mixed into a printed series.

Called by gpf_run.py --dataset ce after the documents are combined; writes lib/ce/analysis.json.
"""
import re

LENSES = [("investor", "Investor", "How exposed is the business to the move away from coal?"),
          ("sustainability", "Sustainability", "Are emissions and energy use falling, and against what target?"),
          ("disclosure", "Disclosure quality", "How far do the reports agree with themselves and with each other?")]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

# Burning one tonne of coal, CO2 only. IPCC 2006 Guidelines, Volume 2, Chapter 1: default net calorific value (Table 1.2) x default
# CO2 emission factor (Table 1.4) for sub-bituminous coal. Indonesia's national average for its own coal (Ministry of Energy and
# Mineral Resources) is given beside it in the method text.
IPCC_NCV, IPCC_EF = 18.9, 96.1            # TJ per thousand tonnes; tCO2 per TJ
NAT_NCV, NAT_EF = 19.8, 99.718
IPCC_T = IPCC_NCV * IPCC_EF / 1000        # 1.816 tCO2 per tonne
NAT_T = NAT_NCV * NAT_EF / 1000           # 1.974 tCO2 per tonne
IPCC_URL = "https://www.ipcc-nggip.iges.or.jp/public/2006gl/pdf/2_Volume2/V2_1_Ch1_Introduction.pdf"
ESDM_URL = "https://www.esdm.go.id/assets/media/content/content-faktor-emisi-bahan-bakar-minyak-bbm-dan-batubara.pdf"


def pct(x, d=1): return f"{x:.{d}f}%"
def grew(x, d=1): return f"rose {pct(x, d)}" if x >= 0 else f"fell {pct(-x, d)}"
def kt(v): return f"{v / 1000:,.0f} thousand tCO2e"
def pl(n, one, many): return f"{n} {one if n == 1 else many}"


def build(ctx, dmap, result, company):
    rows, checks, top = ctx["rows"], ctx["checks"], ctx["top"]
    DOC_URL = {k: tuple(v) for k, v in (company.get("documents") or {}).items()}
    used, charts = {}, []

    def P(dp, y):
        r = rows.get((dp, y)); return r["primary"] if r and r["primary"] else None

    def V(dp, y, chart=None):
        p = P(dp, y)
        if p is None or p.get("norm") is None or p.get("dash"): return None
        if chart: used.setdefault(chart, set()).add((p["src"], p["page"]))
        return p["norm"]

    def cite(chart, ref):
        m = re.match(r"(.+) p\. (\d+)", ref or "")
        if m: used.setdefault(chart, set()).add((m.group(1), int(m.group(2))))

    def sources(chart):
        by = {}
        for src, page in used.get(chart, ()): by.setdefault(src, set()).add(page)
        out = []
        for src in sorted(by, key=lambda s: (-int(re.search(r"20\d\d", s).group()), s)):
            name, url = DOC_URL.get(src, (src, None)); pages = sorted(by[src])
            out.append({"label": f"{name}, p. {', '.join(map(str, pages))}", "url": (url + f"#page={pages[0]}") if url else None})
        return out

    def lens(**k): return {a: b for a, b in k.items() if b is not None and b != ""}
    def pin(x, series, text): return {"x": str(x), "series": series, "text": text}

    def chart(cid, title, kind, unit, x, series, method, lenses, caveat=None, extra=None):
        for l in lenses.values():
            l["pins"] = [p for p in l.get("pins", []) if p]
            for i, p in enumerate(l["pins"], 1): p["n"] = i
        c = {"id": cid, "title": title, "kind": kind, "unit": unit, "x": [str(v) for v in x], "series": series, "method": method, "lenses": lenses,
             "caveat": caveat or (company.get("caveats") or {}).get(cid), "sources": sources(cid)}
        if extra:
            more = extra.pop("moreSources", None)
            c.update(extra)
            if more: c["sources"] = c["sources"] + more
        charts.append(c)

    STM = {r["id"]: r for b in result["blocks"] for r in b["rows"]}

    def said(dp):
        st = (STM.get(dp) or {}).get("statement")
        return st if st and st["state"] == "ok" else None

    def answer(dp):
        s = said(dp); return s["answer"] if s else None

    Y = list(range(2020, top + 1))
    have = lambda *dps: [y for y in Y if all(V(d, y) is not None for d in dps)]
    held = list(company.get("heldBack") or [])
    name = company["name"]

    # ------------------------------------------------------------------ 1 emissions by type
    ye = have("EM01", "EM02")
    if ye:
        t, f = ye[-1], ye[0]
        s12 = {y: V("EM01", y, "emissions") + V("EM02", y, "emissions") for y in ye}
        lu = {y: V("EM08", y, "emissions") for y in ye}
        s3 = V("EM05", t, "emissions"); cats = answer("EM07"); dash11 = bool(P("EM06", t) and P("EM06", t).get("dash"))
        if said("EM07"): cite("emissions", said("EM07")["ref"])
        if P("EM06", t): used.setdefault("emissions", set()).add((P("EM06", t)["src"], P("EM06", t)["page"]))
        series = [{"key": "s1", "label": "Scope 1", "slot": 1, "values": [round(V("EM01", y) / 1000, 1) for y in ye]},
                  {"key": "s2", "label": "Scope 2", "slot": 2, "values": [round(V("EM02", y) / 1000, 1) for y in ye]}]
        if any(v is not None for v in lu.values()):
            series.append({"key": "lu", "label": "Land-use change (printed outside the Scope 1 total)", "slot": 3, "values": [round(lu[y] / 1000, 1) if lu[y] is not None else None for y in ye]})
        scope3 = (f"Scope 3 as printed is {s3:,.0f} tCO2e in {t}" + (f" and covers {cats[0].lower() + cats[1:]}" if cats else "") + ".") if s3 is not None else "No Scope 3 total was located."
        chart("emissions", "Emissions the company reports, by type", "stack", "Thousand tCO2e", ye, series,
              "Scope 1, Scope 2 and land-use change emissions as printed, in thousand tonnes of CO2-equivalent. Land-use change is drawn as its own band because the company "
              "prints it on a separate line, outside the Scope 1 total it uses for its headline figures. Scope 3 is not drawn: see the marks.",
              {"sustainability": lens(emph=["s1", "s2"], pins=[pin(t, "s1", f"Scope 1 and 2: {kt(s12[t])} in {t}" + (f"; {kt(s12[f])} in {f}." if f != t else "."))],
                                      reading=(f"From {f} to {t}, Scope 1 and 2 emissions {grew((s12[t] / s12[f] - 1) * 100)}." if f != t else f"Scope 1 and 2 emissions were {kt(s12[t])} in {t}.")),
               "investor": lens(emph=["lu"] if lu.get(t) is not None else ["s1", "s2"],
                                pins=[lu.get(t) is not None and pin(t, "lu", f"Land-use change: {kt(lu[t])} in {t}, {pct(lu[t] / s12[t] * 100, 0)} of the size of Scope 1 and 2."),
                                      pin(t, None, scope3 + (" Emissions from customers burning the coal are printed as a dash." if dash11 else ""))],
                                reading=(f"With land-use change, direct emissions in {t} are {kt(V('EM09', t, 'emissions'))}; the Scope 1 total the company uses is {kt(V('EM01', t))}." if V("EM09", t) is not None else
                                         f"Scope 1 and 2 emissions were {kt(s12[t])} in {t}.")),
               "disclosure": lens(emph=["s1", "s2", "lu"], pins=[pin(t, None, scope3 + (" Emissions from customers burning the coal are printed as a dash, not as a figure." if dash11 else ""))],
                                  reading="The printed Scope 3 total covers a small part of the value chain; the largest category for a coal producer, the burning of the coal it sells, is not quantified." if dash11 or s3 is None or (s12.get(t) and s3 < 0.05 * s12[t]) else "Scope 3 is printed as a total.")})

    # ------------------------------------------------------------------ 2 burning the coal sold: SANARA estimate beside the printed figures
    vol_dp = next((d for d in ("OP02", "OP01") if V(d, top) is not None), None)
    if vol_dp and ye and top in ye:
        t = top; vol = V(vol_dp, t, "soldcoal"); what = "sold" if vol_dp == "OP02" else "produced"
        est, est_nat = vol * IPCC_T, vol * NAT_T                                        # million tonnes x tCO2 per tonne = million tCO2
        s12m = (V("EM01", t, "soldcoal") + V("EM02", t, "soldcoal")) / 1e6
        bars = [("Estimated: burning the coal " + what, est), ("Scope 1 and 2 (printed)", s12m)]
        if V("EM08", t) is not None: bars.append(("Land-use change (printed)", V("EM08", t, "soldcoal") / 1e6))
        if V("EM05", t) is not None: bars.append((f"Scope 3 (printed: {V('EM05', t):,.0f} tCO2e)", V("EM05", t, "soldcoal") / 1e6))
        chart("soldcoal", f"Emissions from burning the coal {what}, estimated, beside what the company prints, {t}", "hbars", "Million tCO2e", [b[0] for b in bars],
              [{"key": "x", "label": "Million tCO2e", "slot": 1, "values": [round(b[1], 3 if b[1] < 0.1 else 2) for b in bars]}],
              f"Estimate = coal {what} ({vol:,.2f} million tonnes, as printed) x {IPCC_T:.3f} tCO2 per tonne. The factor is the IPCC 2006 default for sub-bituminous coal: "
              f"net calorific value {IPCC_NCV} TJ per thousand tonnes x {IPCC_EF} tCO2 per TJ. CO2 only; methane and nitrous oxide from combustion are left out. "
              f"With Indonesia's national average for its coal ({NAT_NCV} TJ per thousand tonnes x {NAT_EF} tCO2 per TJ = {NAT_T:.3f} tCO2 per tonne) the estimate is {est_nat:,.1f} million tCO2.",
              {"investor": lens(emph=["x"], pins=[pin(bars[0][0], "x", f"About {est:,.0f} million tCO2, {est / s12m:,.0f} times the Scope 1 and 2 emissions the company prints for {t}.")],
                                reading=f"Burning the {vol:,.1f} million tonnes of coal {what} in {t} releases an estimated {est:,.0f} million tCO2. The company does not print this figure."),
               "disclosure": lens(emph=["x"], pins=[pin(bars[0][0], "x", "This bar is calculated by SANARA from the printed volume and a default factor. The other bars are the company's printed figures.")],
                                  reading="The comparison shows the size of the category the printed Scope 3 total leaves out.")},
              caveat=f"SANARA estimate, not a figure printed by {name}. It uses a default factor for a coal rank, not the measured energy content of the company's coal, and should be read as an order of magnitude.",
              extra={"badge": "SANARA estimate", "moreSources": [{"label": "IPCC 2006 Guidelines, Volume 2, Chapter 1, Tables 1.2 and 1.4", "url": IPCC_URL},
                                                                {"label": "Ministry of Energy and Mineral Resources: national emission factors for fuel and coal", "url": ESDM_URL}]})
    elif ye:
        held.append({"item": "Estimated emissions from burning the coal sold", "why": "The reports read so far do not print a company-wide coal sales or production volume that both readings agreed on, so the estimate is not calculated."})

    # ------------------------------------------------------------------ 3 intensity per tonne
    yi = have("EM11")
    if len(yi) >= 2:
        t, f = yi[-1], yi[0]
        ser = [{"key": "printed", "label": "As printed", "slot": 1, "values": [round(V("EM11", y, "intensity") * 1000, 2) for y in yi]}]
        calc = {y: V("EM04", y) / (V("OP01", y) * 1e6) * 1000 for y in yi if V("EM04", y) is not None and V("OP01", y)}
        if len(calc) >= 2:
            for y in calc: V("EM04", y, "intensity"); V("OP01", y, "intensity")
            ser.append({"key": "calc", "label": "Scope 1 and 2 divided by production", "slot": 2, "values": [round(calc[y], 2) if y in calc else None for y in yi]})
        c6 = [c for c in checks if c["id"] == "C6"]
        chart("intensity", "Emission intensity per tonne of coal", "line", "kg CO2e per tonne", yi, ser,
              "The intensity the company prints, converted from tonnes to kilograms of CO2-equivalent per tonne of coal. Where a company-wide production figure was read, Scope 1 and 2 divided by production is drawn beside it.",
              {"sustainability": lens(emph=["printed"], pins=[pin(t, "printed", f"{V('EM11', t) * 1000:,.1f} kg per tonne in {t}; {V('EM11', f) * 1000:,.1f} in {f}.")],
                                      reading=f"Printed intensity {'rose' if V('EM11', t) > V('EM11', f) else 'fell' if V('EM11', t) < V('EM11', f) else 'was unchanged'} from {V('EM11', f) * 1000:,.1f} to {V('EM11', t) * 1000:,.1f} kg CO2e per tonne between {f} and {t}."),
               "disclosure": lens(emph=["printed", "calc"] if len(ser) > 1 else ["printed"], pins=[],
                                  reading=(f"In {sum(c['ok'] for c in c6)} of {len(c6)} years the printed intensity equals Scope 1 and 2 divided by company-wide production." if c6 else
                                           "No company-wide production figure was read, so the printed intensity could not be recalculated."))})

    # ------------------------------------------------------------------ 4 energy
    yn = have("EN01")
    if len(yn) >= 2:
        t, f = yn[-1], yn[0]; d = V("EN02", t, "energy")
        chart("energy", "Energy consumption", "bars", "Million GJ", yn, [{"key": "gj", "label": "Total energy consumption", "slot": 1, "values": [round(V("EN01", y, "energy") / 1e6, 2) for y in yn]}],
              "Total energy used inside the organisation as printed, in million gigajoules.",
              {"sustainability": lens(emph=["gj"], pins=[pin(t, "gj", f"{V('EN01', t) / 1e6:,.1f} million GJ in {t}" + (f"; diesel and biodiesel {d:,.0f} kilolitres." if d else "."))],
                                      reading=f"From {f} to {t}, energy consumption {grew((V('EN01', t) / V('EN01', f) - 1) * 100)}."),
               "investor": lens(emph=["gj"], pins=[], reading=f"Energy use {grew((V('EN01', t) / V('EN01', f) - 1) * 100)} between {f} and {t}." + (f" Renewable energy consumed in {t}: {V('EN06', t, 'energy'):,.0f} GJ." if V("EN06", t) is not None else ""))})

    # ------------------------------------------------------------------ 5 reductions claimed
    yr = have("TR05")
    if yr:
        t = yr[-1]; bau = V("TR06", t, "reductions"); a12 = V("EM04", t) if V("EM04", t) is not None else None
        tgt = said("TR03"); basis = answer("TR04")
        if tgt: cite("reductions", tgt["ref"])
        e12 = lambda y: V("EM04", y) if V("EM04", y) is not None else (V("EM01", y) + V("EM02", y)) if V("EM01", y) is not None and V("EM02", y) is not None else None
        f12 = next((y for y in yr if e12(y) is not None), None)
        chart("reductions", "Emission reductions the company reports", "bars", "Thousand tCO2e", yr, [{"key": "red", "label": "Reduction reported for the year", "slot": 2, "values": [round(V("TR05", y, "reductions") / 1000, 1) for y in yr]}],
              "The total the company reports for its emission reduction programmes in each year, as printed. A reduction measured against a business-as-usual projection is the gap between projected and actual emissions; it is not a fall in emissions from the year before.",
              {"sustainability": lens(emph=["red"], pins=[pin(t, "red", f"{kt(V('TR05', t))} reported for {t}" + (f", against business-as-usual emissions of {kt(bau)}." if bau else "."))],
                                      reading=(f"The target is measured against {basis.lower()}. " if basis and basis != "Not stated" else "") +
                                              (f"Over {f12} to {t}, Scope 1 and 2 emissions {grew((e12(t) / e12(f12) - 1) * 100)}." if e12(t) and f12 and f12 != t else "")),
               "investor": lens(emph=["red"], pins=[], reading=(f"Stated target: {tgt['answer'][:220]}" if tgt else "No interim reduction target was located."))})

    # ------------------------------------------------------------------ statements and single figures, as printed
    def table(cid, title, ids, method, lenses_):
        rws = []
        for i in ids:
            r = STM.get(i)
            if not r: continue
            if "statement" in r:
                st = r.get("statement"); ok = st and st["state"] == "ok"
                ans = st["answer"] if ok else "Not located in the documents read" if not st else "Read once only; held until confirmed"
                if ok and st.get("conflict"):
                    ans += ". Also stated: " + "; ".join(f"{m['answer']} ({m['ref']})" for m in st["more"])
                    for m in st["more"]: cite(cid, m["ref"])
                rws.append({"id": i, "name": r["name"], "answer": ans, "quote": st.get("quote") if ok else None, "ref": st.get("ref") if ok else None})
                if ok: cite(cid, st["ref"])
            else:
                ys = [y for y in sorted(r.get("years") or {}, reverse=True) if r["years"][y]["state"] == "ok"]
                if ys:
                    c = r["years"][ys[0]]; cite(cid, c["ref"]); p = P(i, int(ys[0])); want = dmap[i]["unit"]
                    val = c["value"] if not c["unit"] or c["unit"].lower() in c["value"].lower() else f"{c['value']} {c['unit']}"
                    # one English number format for single figures: the value in the datapoint's unit; ranges and ratios stay as printed
                    if p and p.get("norm") is not None and not re.search(r"[A-Za-z]", c["value"]) and "/" not in c["unit"] and " per " not in want and want != "Year":
                        n = p["norm"]; val = (f"{n:,.0f}" if abs(n) >= 1000 else f"{n:,.1f}" if abs(n) >= 100 else f"{n:,.2f}") + " " + (want if want.isupper() or want[:1].islower() or want.startswith(("GJ", "MW", "IDR", "tCO2e")) else want[0].lower() + want[1:])
                    rws.append({"id": i, "name": r["name"], "answer": f"{val} ({ys[0]})", "quote": c.get("label") or None, "ref": c["ref"]})
                else:
                    rws.append({"id": i, "name": r["name"], "answer": "Read once only; held until confirmed" if r.get("years") else "Not located in the documents read", "quote": None, "ref": None})
        if rws: chart(cid, title, "table", "", [], [], method, lenses_, extra={"rows": rws})

    NOTLOC = "'Not located' means the documents read do not print it; it is not a finding that the company has no such policy, plan or figure."
    table("targets", "What the company states about targets", ["TR01", "TR02", "TR03", "TR04", "TR09", "TR06"],
          "Each answer is taken from a sentence or figure in the report, quoted beside it. " + NOTLOC,
          {"sustainability": lens(emph=[], pins=[], reading="Targets are shown as stated, with the sentence they come from."),
           "investor": lens(emph=[], pins=[], reading="What the net-zero commitment covers and what the interim target is measured against.")})
    table("transition", "The business beyond mining coal", ["OP05", "OP01", "OP02", "TR07", "TR08", "EN05", "TR10", "EM10"],
          "Single figures the reports print about the size of the coal business and what sits beside it. " + NOTLOC,
          {"investor": lens(emph=[], pins=[], reading="Reserves, volumes, coal-fired power owned, and the business outside coal, as printed.")})
    table("risk", "Climate risk and governance, as stated", ["CR01", "CR02", "CR03", "CR04", "CR05", "CR06", "CR08", "CR09"],
          "Each answer is taken from a sentence in the report, quoted beside it. " + NOTLOC,
          {"investor": lens(emph=[], pins=[], reading="Whether climate risk is overseen at board level, tested against scenarios and priced.")})
    table("method", "How the emissions figures are produced", ["EM13", "EM14", "EM15", "EM16", "EM07", "CR07"],
          "The boundary, calculation standard and assurance the report states for its emissions data. " + NOTLOC,
          {"disclosure": lens(emph=[], pins=[], reading="Boundary, method and assurance as the report states them.")})

    # ------------------------------------------------------------------ disclosure checks
    def unlink(d): return re.sub(r"^[A-Z]{2}\d{2}: ", "", d)
    def subject(c): return dmap[c["cells"][0]]["name"] if c.get("cells") and c["cells"][0] in dmap else ""
    arith = [{"name": c["name"], "year": c["year"], "result": "Does not tie" if c["ok"] is False else "Ties", "detail": c["detail"]} for c in checks if c["id"] in ("C1", "C2") and c["ok"] is not None]
    ties = list(arith)                                                              # the intensity comparison is listed with them but is not counted as an arithmetic check
    arith += [{"name": c["name"], "year": c["year"], "result": "Matches" if c["ok"] else "Differs", "detail": c["detail"]} for c in checks if c["id"] == "C6"]
    conf = [{"name": subject(c), "year": c["year"], "detail": unlink(c["detail"])} for c in checks if c["id"] == "C3"]
    rest = [{"name": subject(c), "year": c["year"], "detail": unlink(c["detail"])} for c in checks if c["id"] == "C4"]
    for c in checks:
        for m in re.finditer(r"\(?((?:SR|AR|FS) 20\d\d) p\. (\d+)", c["detail"]): used.setdefault("checks", set()).add((m.group(1), int(m.group(2))))
    chart("checks", "Where the reports agree and disagree with themselves", "checks", "", [], [],
          "Arithmetic checks compare printed components with printed totals, allowing for the precision each figure is printed to. A figure 'printed two ways' appears with different values in one report or in two reports of the same year. 'Restated' means a later report prints a different figure for the same year in a table.",
          {"disclosure": lens(emph=[], pins=[], reading=f"{sum(a['result'] == 'Does not tie' for a in ties)} of {len(ties)} arithmetic checks do not tie; {pl(len(conf), 'figure is', 'figures are')} printed two ways; {pl(len(rest), 'figure was', 'figures were')} restated between reports.")},
          extra={"arith": arith, "conflicts": conf, "restated": rest, "figUnit": "tCO2e",
                 "notes": [{"text": n["text"], "ref": n["ref"], "url": (DOC_URL[n["doc"]][1] + f"#page={n['page']}") if DOC_URL.get(n.get("doc"), (None, None))[1] else None} for n in company.get("notes") or []]})

    # ------------------------------------------------------------------ headline
    H = []
    if ye:
        t, f = ye[-1], ye[0]
        H.append({"label": "Scope 1 and 2 emissions", "value": f"{s12[t] / 1e6:,.2f} Mt", "note": f"CO2e, {t} · {s12[f] / 1e6:,.2f} Mt in {f}" if f != t else f"CO2e, {t}", "lens": "sustainability"})
        if lu.get(t) is not None: H.append({"label": "Land-use change, outside the Scope 1 total", "value": f"{lu[t] / 1e6:,.2f} Mt", "note": f"CO2e, {t}", "lens": "investor"})
        if s3 is not None: H.append({"label": "Scope 3 as printed", "value": f"{s3:,.0f} t", "note": (cats[0].lower() + cats[1:])[:40] + f", {t}" if cats else f"CO2e, {t}", "lens": "investor"})
    sc = next((c for c in charts if c["id"] == "soldcoal"), None)
    if sc: H.append({"label": "Burning the coal sold, estimated", "value": f"{sc['series'][0]['values'][0]:,.0f} Mt", "note": f"CO2, {top} · SANARA estimate", "lens": "investor"})
    if ties or conf: H.append({"label": "Arithmetic checks that do not tie", "value": f"{sum(a['result'] == 'Does not tie' for a in ties)} of {len(ties)}", "note": f"{pl(len(conf), 'figure', 'figures')} printed two ways", "lens": "disclosure"})

    order = {"investor": ["emissions", "soldcoal", "transition", "targets", "risk", "energy"],
             "sustainability": ["emissions", "intensity", "energy", "reductions", "targets"],
             "disclosure": ["checks", "emissions", "soldcoal", "intensity", "method"]}
    byid = {c["id"]: c for c in charts}
    order = {l: [i for i in ids if i in byid and l in byid[i]["lenses"]] for l, ids in order.items()}
    d = result["run"]["combined"]
    return {"company": {"ticker": company["ticker"], "name": name, "industry": company.get("industry", "")},
            "years": [min((y for (dp, y), r in rows.items() if r["primary"] and y >= Y[0]), default=top), top],
            "updated": f"{int(d[8:10])} {MONTHS[int(d[5:7]) - 1]} {d[:4]}", "definitions": result["run"]["definitions"],
            "lenses": [{"key": k, "name": n, "question": q, "charts": order[k]} for k, n, q in LENSES], "headline": H, "charts": charts, "bonds": [], "heldBack": held,
            "documents": [{"label": DOC_URL.get(r["label"], (r["label"],))[0], "url": DOC_URL.get(r["label"], (None, None))[1], "pages": r["pagesRead"]} for r in result["runs"]]}
