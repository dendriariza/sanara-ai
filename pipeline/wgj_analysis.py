"""Workers and Green Jobs: the analysis layer for coal companies. One calculation, several views.

Same contract as gpf_analysis.py and ce_analysis.py: every chart is built once; a lens (investor, workforce, disclosure) only
changes which series keep their colour, the numbered marks and the sentence under the title. Marks state what the reports print.
Anything SANARA works out from printed figures (a share, a count divided by a total) is labelled as calculated.

Two inputs:
  qc_exports/QC_<TICKER>_run_*.xlsx       the latest 50-datapoint reading of each company's 2025 report (not reviewed)
  taxonomy/workers-green-jobs/readings/   a longer reading of one company's reports over several years, with the transition
                                          module (X01 to X12), where one has been done
Writes lib/wgj/analysis.json, keyed by ticker.   Run:  python3 -I pipeline/wgj_analysis.py
"""
import glob, json, pathlib, re, statistics, datetime
import openpyxl

ROOT = pathlib.Path(__file__).resolve().parent.parent
TAX = ROOT / "taxonomy" / "workers-green-jobs"
OUT = ROOT / "lib" / "wgj" / "analysis.json"
YEAR = 2025
NOT_APPLICABLE = {"G14a", "G14b"}                       # banks only
GREEN = ["G05", "G06", "G07", "G08", "G09", "G12", "G15", "G16"]
LENSES = [("investor", "Investor", "How far does the company depend on contract and outsourced labour, and how far has its shift away from coal gone?"),
          ("workforce", "Workforce", "Who does the work, on what terms, and how are they being prepared for change?"),
          ("disclosure", "Disclosure quality", "What do the reports print about jobs, and what do they leave out?")]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
ADDED = "Added from a longer reading of the report"
READ = {"agree": "Both readings agree", "ADDED": ADDED, "AUDITOR ONLY": "Found by one reading only", "DISAGREE": "The two readings disagree",
        "GATE FAIL": "Failed an on-page check", "GAP": "Not found in the report", "RULE": "Recorded by rule or left for a reviewer", "MANUAL": "Recorded by rule or left for a reviewer"}


def n0(v): return f"{v:,.0f}"
def pc(v, d=1): return f"{v:.{d}f}%"
def clean(s): return re.sub(r"\s+", " ", str(s)).strip()
def cut(s, n=260):
    s = clean(s); return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + " …"


def load_qc(ticker):
    f = sorted(glob.glob(str(ROOT / "qc_exports" / f"QC_{ticker}_run_*.xlsx")))[-1]
    ws = openpyxl.load_workbook(f, read_only=True, data_only=True)["QC"]
    rows = list(ws.iter_rows(values_only=True)); head = list(rows[0])
    out = {}
    for r in rows[1:]:
        if not r[0]: continue
        d = dict(zip(head, r))
        out[d["Datapoint ID"]] = {"name": d["Datapoint"], "unit": d["Unit"], "value": d["Result"], "status": str(d["Disclosure Status"] or ""),
                                  "page": d["Page No."], "quote": d["Excerpt / Quote"], "note": d["Boundary note"], "check": str(d["AI check"] or ""),
                                  "disclosed": str(d["Disclosure Status"] or "").startswith("Disclosed")}
    return out, pathlib.Path(f).name


def num(q, k):
    r = q.get(k)
    if not r or not r["disclosed"]: return None
    try: return float(r["value"])
    except (TypeError, ValueError): return None


def answer(k, r):
    """A datapoint's result in words, for the table charts."""
    if not r["disclosed"]: return "Not found in the report"
    v, u = r["value"], (r["unit"] or "")
    if isinstance(v, str) and v in ("Y", "N"): return v
    try: x = float(v)
    except (TypeError, ValueError): return clean(v)
    if k == "C02": return f"{x:g}% of the minimum wage" if x >= 10 else "Equal to the minimum wage" if x == 1 else f"{x:g} times the minimum wage"
    if k == "C03": return (f"{x:g}%" if x >= 10 else f"{x:g}") + " (women to men)"
    if k == "J05": return f"{x:g} (base as the report states it)"
    if u.startswith("%"): return pc(x, 2).replace(".00%", "%")
    if u.startswith("Hours"): return f"{x:g} hours per employee"
    if u.startswith("IDR"): return f"IDR {x:,.0f} million"
    if u in ("Persons", "Count"): return n0(x)
    return f"{x:g}"


def build_company(t, qc, C, peers, reading):
    q = qc[t]; name = C["companies"][t]["name"]; url = C["companies"][t]["url"]
    doc = f"Sustainability Report {YEAR}"
    used, charts = {}, []
    def src(chart, k, tk=t):
        p = qc[tk][k]["page"] if k in qc[tk] else None
        if p: used.setdefault(chart, {}).setdefault(tk, set()).add(int(p))
    def cite(chart, d, page): used.setdefault(chart, {}).setdefault(("doc", d), set()).add(int(page))
    def sources(chart):
        out = []
        for key, pages in used.get(chart, {}).items():
            pages = sorted(pages)
            if isinstance(key, tuple):
                label, u, _ = reading["documents"][key[1]]; out.append((f"{label}, p. {', '.join(map(str, pages))}", u, pages[0], "0" + label[::-1]))
            else:
                u = C["companies"][key]["url"]; who = "" if key == t else C["companies"][key]["name"] + ": "
                out.append((f"{who}{doc}, p. {', '.join(map(str, pages))}", u, pages[0], ("1" if key == t else "2") + key))
        out.sort(key=lambda x: x[3])
        return [{"label": l, "url": f"{u}#page={p}" if u else None} for l, u, p, _ in out]
    def add(c): c["sources"] = sources(c["id"]); c.setdefault("caveat", None); charts.append(c)
    def row(chart, k):
        r = q[k]; src(chart, k) if r["disclosed"] else None
        quote = cut(r["quote"]) if r["disclosed"] and r["quote"] else None
        if k == "G07" and quote:                        # the role, not the person: a quote from an organisation chart starts with the holder's name
            first = clean(r["value"]).split(";")[0].strip(); i = quote.rfind(first)
            if i > 0: quote = quote[i:]
        return {"id": k, "name": r["name"], "answer": answer(k, r), "quote": quote,
                "ref": f"{doc}, p. {r['page']}" if r["disclosed"] and r["page"] else None}

    emp, perm, fixed, outs = num(q, "G10"), num(q, "J01"), num(q, "J02"), num(q, "J03")
    women, wmgmt, train = num(q, "I01"), num(q, "I02"), num(q, "T01")
    applicable = [k for k in q if k not in NOT_APPLICABLE]
    disclosed = sum(1 for k in applicable if q[k]["disclosed"])
    green = sum(1 for k in GREEN if q[k]["disclosed"])
    def dcount(tk): return sum(1 for k in qc[tk] if k not in NOT_APPLICABLE and qc[tk][k]["disclosed"])
    med = statistics.median(dcount(p) for p in peers)
    share = outs / (emp + outs) * 100 if outs is not None and emp else None
    basis = C.get("basis", {})
    def lab(tk, k): b = basis.get(k if isinstance(k, str) else k[0], {}).get(tk); return C["companies"][tk]["name"] + (f" ({b})" if b else "")

    # ---- who the work depends on (2025)
    x, vals = [], []
    for label, v, k in (("Permanent employees", perm, "J01"), ("Fixed-term employees", fixed, "J02"), ("Outsourced and contractor workers", outs, "J03")):
        if v is not None: x.append(label); vals.append(v); src("structure", k)
    if x:
        fx = fixed / emp * 100 if fixed is not None and emp else None
        inv = ({"pins": [{"n": 1, "x": "Outsourced and contractor workers", "series": None, "text": f"{n0(outs)} outsourced and contractor workers against {n0(emp)} employees: {pc(share)} of everyone the report counts."}],
                "reading": f"Outsourced and contractor workers are {pc(share)} of all workers in {YEAR}."} if share is not None and outs > 0 else
               {"reading": "The report prints no outsourced or contractor workers." if outs == 0 else "The report does not print how many outsourced or contractor workers the company uses."})
        wf = {"pins": [{"n": 1, "x": "Fixed-term employees", "series": None, "text": f"{n0(fixed)} of {n0(emp)} employees are on fixed-term contracts."}],
              "reading": f"{pc(fx)} of employees are on fixed-term contracts in {YEAR}."} if fx is not None else {}
        add({"id": "structure", "title": f"Who the work depends on, {YEAR}", "kind": "hbars", "unit": "People", "x": x,
             "series": [{"key": "x", "label": "People", "slot": 1, "values": vals}],
             "method": "Permanent employees, fixed-term employees and workers who are not employees (outsourced, subcontractor or third-party workers), as the report prints them at year end. The shares in the marks are calculated from these figures.",
             "lenses": {"investor": inv, "workforce": wf}})

    # ---- peer charts: one bar per company whose report prints the figure
    def peer(cid, title, unit, fn, method, key, lens_keys, text, caveat=None, badge=None):
        rows = [(lab(p, key), fn(p), p) for p in peers]; missing = [C["companies"][p]["name"] for _, v, p in rows if v is None]
        rows = sorted([r for r in rows if r[1] is not None], key=lambda r: -r[1])
        if len(rows) < 3: return
        for _, _, p in rows:
            for k in ([key] if isinstance(key, str) else key): src(cid, k, p)
        mine = next((r for r in rows if r[2] == t), None)
        rank = (rows.index(mine) + 1) if mine else None
        L = ({"pins": [{"n": 1, "x": mine[0], "series": None, "text": text(mine[1], rank, len(rows))}], "reading": text(mine[1], rank, len(rows))} if mine
             else {"reading": f"{name}'s report does not print this figure."})
        cav = " ".join(filter(None, [caveat, ("Not printed by: " + ", ".join(missing) + ".") if missing else None, "Bumi Resources is held out until its mining subsidiaries are read."]))
        c = {"id": cid, "title": title, "kind": "hbars", "unit": unit, "x": [r[0] for r in rows],
             "series": [{"key": "x", "label": unit, "slot": 1, "values": [round(r[1], 2) for r in rows]}], "method": method,
             "lenses": {k: L for k in lens_keys}, "caveat": cav}
        if badge: c["badge"] = badge
        add(c)

    def oshare(p):
        e, o = num(qc[p], "G10"), num(qc[p], "J03"); return o / (e + o) * 100 if e and o is not None else None
    peer("peer_outsourced", f"Outsourced and contractor workers as a share of all workers, {YEAR}", "% of all workers", oshare,
         "Workers who are not employees divided by employees plus those workers, each as printed in the company's own report. The categories counted as not employees differ between reports (outsourced staff, subcontractors, business partners).",
         ["J03", "G10"], ["investor"], lambda v, r, n: f"{name}: {pc(v)}, {'the highest' if r == 1 else 'the lowest' if r == n else f'number {r}'} of the {n} companies that print the figure.", badge="Calculated")
    peer("peer_women", f"Women as a share of employees, {YEAR}", "% of employees", lambda p: num(qc[p], "I01"),
         "Women as a share of total employees, as printed or calculated from the report's own gender table. A basis in brackets marks a figure that covers part of the workforce.",
         "I01", ["workforce"], lambda v, r, n: f"{name}: {pc(v)}, number {r} of {n}.")
    peer("peer_women_mgmt", f"Women as a share of management, {YEAR}", "% of management", lambda p: num(qc[p], "I02"),
         "Women as a share of management positions. Mid-level and above counts as management; most figures are calculated from the report's table of employees by level and gender.",
         "I02", ["workforce"], lambda v, r, n: f"{name}: {pc(v)}, number {r} of {n}.", caveat="The levels each report counts as management are not the same.")
    peer("peer_training", f"Training hours per employee, {YEAR}", "Hours per employee", lambda p: num(qc[p], "T01"),
         "Average training hours per employee in the year, as printed. A basis in brackets marks a report that divides by the employees who were trained, not by all employees, which gives a higher figure.",
         "T01", ["workforce"], lambda v, r, n: f"{name}: {v:g} hours, number {r} of {n}.")
    peer("peer_disclosure", f"Datapoints the {YEAR} report discloses, of {len(applicable)}", "Datapoints", lambda p: float(dcount(p)),
         f"Of the {len(applicable)} datapoints that apply outside banking, the number for which the reading found a figure, a yes or no, or a described policy on a page of the report. Not found is not the same as absent: every gap is still to be confirmed by a reviewer.",
         "G10", ["investor", "disclosure"], lambda v, r, n: f"{name}: {v:.0f} of {len(applicable)}. The median of the {n} companies is {med:g}.")
    used.pop("peer_disclosure", None); charts[-1]["sources"] = []
    added = [C["companies"][p]["name"] for p in peers if any(r["check"] == "ADDED" for r in qc[p].values())]
    if added: charts[-1]["caveat"] = f"The count for {' and '.join(added)} includes datapoints added from a longer reading of the report; the others rest on the first reading alone. " + charts[-1]["caveat"]

    # ---- tables
    def table(cid, title, keys, method, lenses, caveat=None):
        add({"id": cid, "title": title, "kind": "table", "unit": "", "x": [], "series": [], "method": method, "rows": [row(cid, k) for k in keys], "lenses": lenses, "caveat": caveat})
    g7 = q["G07"]
    table("greenjobs", "What the report says about green jobs", GREEN,
          "The eight datapoints that ask about green jobs directly. A job counts as labelled green only when the report itself uses the term. Roles under 'Green job titles named' are SANARA's match of roles the report names against the national list of green occupations (Peta Okupasi Nasional Green Jobs, KKNI, 2022); a role named only as a training or certification topic is not a job the company has.",
          {k: {"reading": f"{green} of 8 green-jobs datapoints are disclosed. " + ("The report labels no job or headcount as green." if not q["G08"]["disclosed"] else "")} for k in ("workforce", "disclosure")},
          caveat=("The two readings did not agree on the roles named; treat the match as provisional." if g7["disclosed"] and g7["check"] in ("DISAGREE", "AUDITOR ONLY") else None))
    table("terms", "Pay, security and progression, as printed", ["C01", "C02", "C03", "J07", "P01", "P02", "P04", "F03"],
          "Each row is one datapoint as the report prints it, with the sentence or table row it was read from. Reports print wage ratios and turnover on different bases, so these are shown company by company and not ranked.",
          {"workforce": {"reading": f"{sum(1 for k in ['C01', 'C02', 'C03', 'J07', 'P01', 'P02', 'P04', 'F03'] if q[k]['disclosed'])} of 8 disclosed."}})
    if not reading: table("safety", "Fatalities and injury rates, as printed", ["J04a", "J04b", "J05", "J06"],
          "Work-related fatalities for employees and for contractors, the lost-time injury frequency rate and safety management certification, as printed. Injury rates are per 1,000,000 hours in some reports and per 200,000 in others, and some do not state the base.",
          {k: {"reading": ("Contractor fatalities are printed." if q["J04b"]["disclosed"] else "The reading found no separate figure for contractor fatalities.")} for k in ("investor", "workforce")})

    # ---- how the datapoints were read
    cnt = {}
    for k in applicable: cnt[READ.get(q[k]["check"], "Recorded by rule or left for a reviewer")] = cnt.get(READ.get(q[k]["check"], "Recorded by rule or left for a reviewer"), 0) + 1
    order = [l for l in dict.fromkeys(READ.values()) if cnt.get(l)]
    add({"id": "readings", "title": "How the datapoints were read", "kind": "hbars", "unit": "Datapoints", "x": order,
         "series": [{"key": "x", "label": "Datapoints", "slot": 1, "values": [cnt[l] for l in order]}],
         "method": "Each report is read twice, once from the page text and once from the page image, and each figure is then checked against the page: the quote must be on the page and the year column must be the reporting year. A reviewer has not yet looked at any of these rows.",
         "lenses": {"disclosure": {"reading": f"{cnt.get('Both readings agree', 0)} of {len(applicable)} datapoints were read the same way twice; {cnt.get('Not found in the report', 0)} were not found."}}})

    lens_charts = {"investor": ["structure", "peer_outsourced", "safety", "peer_disclosure"],
                   "workforce": ["structure", "terms", "peer_women", "peer_women_mgmt", "peer_training", "safety", "greenjobs"],
                   "disclosure": ["peer_disclosure", "greenjobs", "readings"]}
    headline = [
        {"label": "Outsourced and contractor workers", "value": pc(share, 0) if share is not None else "Not printed", "note": f"of all workers, {YEAR} · {n0(outs)} people" if share is not None else f"{YEAR} report", "lens": "investor"},
        {"label": "Employees on fixed-term contracts", "value": pc(fixed / emp * 100, 0) if fixed is not None and emp else "Not printed", "note": f"{n0(fixed)} of {n0(emp)}, {YEAR}" if fixed is not None and emp else f"{YEAR} report", "lens": "workforce"},
        {"label": "Women in the workforce", "value": pc(women) if women is not None else "Not printed", "note": (f"{YEAR} · {pc(wmgmt)} of management" if wmgmt is not None else f"{YEAR}"), "lens": "workforce"},
        {"label": "Datapoints disclosed", "value": f"{disclosed} of {len(applicable)}", "note": f"median of {len(peers)} coal companies: {med:g}", "lens": "disclosure"},
        {"label": "Green-jobs datapoints disclosed", "value": f"{green} of 8", "note": "no job is labelled green" if not q["G08"]["disclosed"] else "", "lens": "disclosure"},
    ]
    held = [{"item": "Injury rates, wage ratios and turnover ranked across companies", "why": "The reports print these on different bases: injury rates per 1,000,000 or 200,000 hours, entry wages as a ratio or a percentage by region, turnover with or without contracts that ended. They are shown company by company until each is put on one basis."},
            {"item": "Green workforce by tier", "why": "Counting workers in coal, in non-coal businesses and in roles on the national green occupation list needs headcount by business or site. Where a report does not print it, no tier is estimated."}]
    documents = [{"label": doc, "url": url, "pages": C["companies"][t]["pages"]}]
    years = [YEAR, YEAR]

    if reading:
        S, D = reading["series"], reading["documents"]
        def ser(key, years_, chart):
            out = []
            for y in years_:
                e = S[key].get(str(y))
                if e: cite(chart, e[1], e[2]); out.append(e[0])
                else: out.append(None)
            return out
        def at(key, y): return S[key][str(y)][0]
        ys = ["2023", "2024", "2025"]; y4 = ["2022", "2023", "2024", "2025"]
        add({"id": "trend_workers", "title": "Employees by contract, and workers who are not employees", "kind": "stack", "unit": "People", "x": ys,
             "series": [{"key": "perm", "label": "Permanent employees", "slot": 1, "values": ser("permanent", ys, "trend_workers")},
                        {"key": "fixed", "label": "Fixed-term employees", "slot": 2, "values": ser("fixed_term", ys, "trend_workers")},
                        {"key": "non", "label": "Workers who are not employees", "slot": 3, "values": ser("non_employee", ys, "trend_workers")}],
             "method": "Year-end headcount as printed in each year's report: permanent employees, temporary and contract employees, and workers who are not employees. " + reading["notes"]["non_employee_2023"],
             "lenses": {"investor": {"emph": ["non"], "pins": [{"n": 1, "x": "2025", "series": "non", "text": f"Workers who are not employees: {n0(at('non_employee', 2025))} in 2025, {n0(at('non_employee', 2023))} in 2023."}],
                                     "reading": f"From 2023 to 2025 workers who are not employees rose {pc((at('non_employee', 2025) / at('non_employee', 2023) - 1) * 100, 0)}; employees rose {pc((at('employees', 2025) / at('employees', 2023) - 1) * 100, 0)}."},
                        "workforce": {"emph": ["perm", "fixed"], "pins": [{"n": 1, "x": "2024", "series": "fixed", "text": f"In 2024 fixed-term employees ({n0(at('fixed_term', 2024))}) outnumbered permanent employees ({n0(at('permanent', 2024))})."},
                                                                         {"n": 2, "x": "2025", "series": "perm", "text": f"In 2025 permanent employees are {n0(at('permanent', 2025))} of {n0(at('employees', 2025))}."}],
                                      "reading": f"Permanent employees were {pc(at('permanent', 2023) / at('employees', 2023) * 100, 0)} of employees in 2023, {pc(at('permanent', 2024) / at('employees', 2024) * 100, 0)} in 2024 and {pc(at('permanent', 2025) / at('employees', 2025) * 100, 0)} in 2025."}}})
        add({"id": "trend_turnover", "title": "Employee turnover, by type", "kind": "line", "unit": "% of employees", "x": y4,
             "series": [{"key": "total", "label": "Total", "slot": 1, "values": ser("turnover", y4, "trend_turnover")},
                        {"key": "invol", "label": "Involuntary", "slot": 2, "values": ser("involuntary", y4, "trend_turnover")},
                        {"key": "vol", "label": "Voluntary", "slot": 3, "values": ser("voluntary", y4, "trend_turnover")}],
             "method": "Turnover rates as printed. The reports do not state what the rate is divided by; see the checks for how the printed rates compare with the printed number of leavers.",
             "lenses": {k: {"emph": ["invol", "total"], "pins": [{"n": 1, "x": "2025", "series": "invol", "text": f"Involuntary turnover: {pc(at('involuntary', 2025), 2)} in 2025, {pc(at('involuntary', 2024), 2)} in 2024."}],
                            "reading": f"Total turnover is {pc(at('turnover', 2025), 2)} in 2025 against {pc(at('turnover', 2024), 2)} in 2024; most of the rise is involuntary."} for k in ("investor", "workforce")}})
        add({"id": "trend_women", "title": "Women in the workforce and in senior management", "kind": "line", "unit": "%", "x": y4,
             "series": [{"key": "all", "label": "Women, % of employees", "slot": 1, "values": ser("women", y4, "trend_women")},
                        {"key": "senior", "label": "Women, % of senior management", "slot": 2, "values": ser("women_senior", y4, "trend_women")}],
             "method": "As printed. The company's own targets are 20% women in the workforce and 15% in senior management by 2025, rising to 25% and 20% by 2030.",
             "lenses": {"workforce": {"pins": [{"n": 1, "x": "2025", "series": "senior", "text": f"Senior management: {pc(at('women_senior', 2025), 2)} in 2025 after three years between 11% and 14%; the 2025 target was 15%."}],
                                      "reading": f"Both 2025 targets are met on the printed figures: {pc(at('women', 2025), 2)} of employees and {pc(at('women_senior', 2025), 2)} of senior management."}}})
        cite("trend_women", "SR 2025", 14)
        add({"id": "trend_training", "title": "Training hours per employee", "kind": "bars", "unit": "Hours per employee", "x": ys,
             "series": [{"key": "h", "label": "Hours per employee", "slot": 1, "values": ser("training", ys, "trend_training")}],
             "method": "Average hours of training per employee, total column, as printed in each year's report.",
             "lenses": {"workforce": {"reading": f"{at('training', 2025):g} hours in 2025, {at('training', 2024):g} in 2024 and {at('training', 2023):g} in 2023."}}})
        add({"id": "solar", "title": "Installed solar capacity (EMITS joint venture)", "kind": "bars", "unit": "MW", "x": ys,
             "series": [{"key": "mw", "label": "MW installed", "slot": 3, "values": ser("solar_mw", ys, "solar")}],
             "method": "Installed solar capacity of the company's solar joint venture at year end, as printed in each year's report. Targets are in the marks and are not drawn.",
             "lenses": {"investor": {"pins": [{"n": 1, "x": "2025", "series": "mw", "text": "The 2023 report gave a target of up to 500 MW installed by 2025; the 2024 report, 350 MW contracted and installed by 2025."}],
                                     "reading": f"{at('solar_mw', 2025):g} MW installed at the end of 2025."}}})
        cite("solar", "SR 2023", 30); cite("solar", "SR 2024", 78)
        fc = sum(at("fatal_con", y) for y in (2022, 2023, 2024, 2025)); fe = sum(at("fatal_emp", y) for y in (2022, 2023, 2024, 2025))
        add({"id": "fatalities", "title": "Work-related fatalities at managed operations", "kind": "bars", "unit": "Lives", "x": y4,
             "series": [{"key": "emp", "label": "Employees", "slot": 1, "values": ser("fatal_emp", y4, "fatalities")},
                        {"key": "con", "label": "Contractors", "slot": 2, "values": ser("fatal_con", y4, "fatalities")}],
             "method": "Fatalities as printed in the health and safety table of each report, employees and contractors separately. The company's stated target is zero fatalities every year for both. Injury rates are not drawn: see the checks.",
             "lenses": {k: {"emph": ["con"], "pins": [{"n": 1, "x": "2025", "series": "con", "text": f"Contractors: {at('fatal_con', 2025)} in 2025, {at('fatal_con', 2023)} in 2023 and {at('fatal_con', 2022)} in 2022. Employees: {at('fatal_emp', 2024)} in 2024."}],
                            "reading": f"{fc} of the {fc + fe} fatalities printed for 2022 to 2025 are contractors."} for k in ("investor", "workforce")}})
        rows = []
        defs = {d["id"]: d["name"] for d in json.loads((TAX / "definitions.json").read_text())["datapoints"]}
        for r in reading["transition"]:
            if r.get("doc"): cite("transition", r["doc"], r["page"])
            rows.append({"id": r["id"], "name": defs[r["id"]], "answer": r["answer"], "quote": r["quote"], "ref": f"{D[r['doc']][0]}, p. {r['page']}" if r.get("doc") else None})
        nd = sum(1 for r in reading["transition"] if r["status"] == "Not disclosed")
        add({"id": "transition", "title": "The shift away from coal, as the reports print it", "kind": "table", "unit": "", "x": [], "series": [], "rows": rows,
             "method": "The transition module: thirteen datapoints on closure plans, diversification, renewable capacity, contractor dependence, local hiring, collective agreements and consultation, read from the 2023, 2024 and 2025 reports. Each answer is what the reports print; 'calculated' marks a share worked out from two printed figures.",
             "lenses": {"investor": {"reading": "Revenue from non-coal business was 12.0% in 2023, the last year the reports print it. The target of 50% moved from 2025 to 2028."},
                        "workforce": {"reading": f"{len(rows) - nd} of {len(rows)} transition datapoints are disclosed. Headcount by site or business is not printed, so workers in coal cannot be counted apart from the rest."},
                        "disclosure": {"reading": f"{nd} of {len(rows)} transition datapoints are not found in any of the three reports."}}})
        # checks: counts against rates
        arith = []
        for y in (2023, 2024, 2025):
            lv, em, pr = at("leavers", y), at("employees", y), at("turnover", y); calc = lv / em * 100
            e1, e2 = S["leavers"][str(y)], S["turnover"][str(y)]; cite("checks", e1[1], e1[2]); cite("checks", e2[1], e2[2])
            arith.append({"name": "Leavers divided by year-end employees, against the printed turnover rate", "year": y,
                          "result": "Matches" if abs(calc - pr) < 0.5 else "Does not match", "detail": f"{n0(lv)} leavers ÷ {n0(em)} employees = {pc(calc, 2)}; printed rate {pc(pr, 2)}"})
        for y in (2023, 2024, 2025):
            p_, f_, em = at("permanent", y), at("fixed_term", y), at("employees", y)
            arith.append({"name": "Permanent plus fixed-term, against total employees", "year": y, "result": "Ties" if p_ + f_ == em else "Does not tie",
                          "detail": f"{n0(p_)} + {n0(f_)} = {n0(p_ + f_)}; total printed {n0(em)}"})
        add({"id": "checks", "title": "Do the workforce figures agree with each other?", "kind": "checks", "unit": "", "x": [], "series": [], "figUnit": "as printed",
             "arith": arith, "conflicts": reading["conflicts"], "restated": reading["revisions"], "notes": [],
             "method": "Arithmetic: a printed count is set against a printed rate or total for the same year. Printed two ways: figures in the same report that cannot both hold. Restated: a figure for the same year, or a target, that a later report prints differently. A count and a rate are taken to match when they are within half a percentage point. Nothing here says which figure is right.",
             "lenses": {"disclosure": {"reading": f"{sum(1 for a in arith if a['result'] in ('Ties', 'Matches'))} of {len(arith)} arithmetic checks agree. The printed turnover rates for 2024 and 2025 are well below the printed number of leavers divided by employees."}}})
        for d_, p_ in (("SR 2025", 115), ("SR 2025", 106), ("SR 2024", 123), ("SR 2024", 197), ("SR 2023", 136), ("SR 2023", 30), ("SR 2024", 78), ("SR 2024", 69), ("SR 2023", 5)): cite("checks", d_, p_)
        charts[-1]["sources"] = sources("checks")
        lens_charts = {"investor": ["transition", "trend_workers", "peer_outsourced", "trend_turnover", "solar", "fatalities", "peer_disclosure"],
                       "workforce": ["trend_workers", "trend_turnover", "terms", "trend_women", "peer_women_mgmt", "trend_training", "peer_training", "fatalities", "transition", "greenjobs"],
                       "disclosure": ["checks", "peer_disclosure", "greenjobs", "transition", "readings"]}
        headline[2] = {"label": "Revenue from non-coal business", "value": "12.0%", "note": "2023, the last year printed · target 50% by 2028", "lens": "investor"}
        headline.insert(1, {"label": "Involuntary turnover", "value": pc(at("involuntary", 2025), 1), "note": f"2025 · {pc(at('involuntary', 2024), 1)} in 2024", "lens": "workforce"})
        headline = [h for h in headline if h["label"] != "Employees on fixed-term contracts"]
        held[1] = {"item": "Green workforce by tier", "why": "The three reports state that employees cannot be categorised by work location and print no headcount by business. Workers in solar, electric vehicles and nature-based businesses cannot be counted apart from workers in coal, so no tier is estimated."}
        documents = [{"label": v[0], "url": v[1], "pages": v[2]} for v in D.values()]
        years = [2022, YEAR]
    else:
        held.append({"item": "Trends over several years and the transition module", "why": f"Only the {YEAR} report has been read for this company. The transition datapoints (closure plans, non-coal revenue, renewable capacity, collective agreements, local hiring) have been read for Indika Energy only."})

    ids = {c["id"] for c in charts}
    today = datetime.date.today()
    return {"company": {"ticker": t, "name": name, "industry": "Coal mining"}, "years": years, "updated": f"{today.day} {MONTHS[today.month - 1]} {today.year}", "definitions": "2.1 draft",
            "lenses": [{"key": k, "name": n, "question": qn, "charts": [c for c in lens_charts[k] if c in ids]} for k, n, qn in LENSES],
            "headline": headline, "charts": charts, "heldBack": held, "documents": documents}


def main():
    C = json.loads((TAX / "companies.json").read_text()); peers = C["peers"]
    qc, files = {}, {}
    for t in peers: qc[t], files[t] = load_qc(t)
    readings = {}
    for t in peers:
        rp = TAX / "readings" / f"{t}.json"
        if not rp.exists(): continue
        readings[t] = json.loads(rp.read_text())
        # datapoints the 50-datapoint reading did not find and the longer reading did: added, and counted as added
        for k, o in readings[t].get("added", {}).items():
            if not qc[t][k]["disclosed"]:
                qc[t][k].update({"value": o["value"], "status": "Disclosed – quantitative", "page": o["page"], "quote": o["quote"], "check": "ADDED", "disclosed": True})
    out = {}
    for t in peers:
        out[t] = build_company(t, qc, C, peers, readings.get(t))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for t, a in out.items(): print(f"{t}: {len(a['charts'])} charts; lenses {[len(l['charts']) for l in a['lenses']]}; from {files[t]}")


if __name__ == "__main__":
    main()
