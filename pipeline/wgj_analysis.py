"""Workers and Green Jobs: the analysis layer for coal companies. One calculation, several views.

Same contract as gpf_analysis.py and ce_analysis.py: every chart is built once; a lens (investor, workforce, disclosure) only
changes which series keep their colour, the numbered marks and the sentence under the title. Marks state what the reports print.
Anything SANARA works out from printed figures (a share, a count divided by a total) is labelled as calculated.

Two inputs:
  qc_exports/QC_<TICKER>_run_*.xlsx       50-datapoint readings (not reviewed). Every file is read; for each company and reporting
                                          year the rows of the latest run are kept, so a later run of one year never drops another
                                          year. The latest year is the company's main view; earlier years feed the time series.
  taxonomy/workers-green-jobs/readings/   a longer reading of one company's reports over several years, with the transition
                                          module (X01 to X12), where one has been done
Writes lib/wgj/analysis.json, keyed by ticker.   Run:  python3 -I pipeline/wgj_analysis.py
"""
import glob, json, pathlib, re, statistics, datetime
import openpyxl

ROOT = pathlib.Path(__file__).resolve().parent.parent
TAX = ROOT / "taxonomy" / "workers-green-jobs"
OUT = ROOT / "lib" / "wgj" / "analysis.json"
PEER_YEAR = 2025                                       # the year every company in the peer group has a report for
NOT_APPLICABLE = {"G14a", "G14b"}                       # banks only
GREEN = ["G05", "G06", "G07", "G08", "G09", "G12", "G15", "G16"]
# G07 is SANARA's match of roles the report names against the national green-occupation list, not something the company
# labels green, so it is shown in the table but not counted as a green-jobs datapoint the company discloses
GREEN_OWN = [k for k in GREEN if k != "G07"]
G07_NAME = "Roles matching green occupations (SANARA's match; not labelled green by the company)"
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


def load_all():
    """{ticker: {year: rows}} from every QC export; a later run replaces an earlier one year by year."""
    out, files = {}, {}
    for f in sorted(glob.glob(str(ROOT / "qc_exports" / "QC_*_run_*.xlsx")), key=lambda f: re.search(r"_run_(\d{8}T\d{6})", f).group(1)):
        ws = openpyxl.load_workbook(f, read_only=True, data_only=True)["QC"]
        rows = list(ws.iter_rows(values_only=True)); head = list(rows[0]); byyear = {}
        for r in rows[1:]:
            if not r[0]: continue
            d = dict(zip(head, r))
            byyear.setdefault((d["COMPANY TICKER"], int(d["Reporting Year"])), {})[d["Datapoint ID"]] = {
                "name": d["Datapoint"], "unit": d["Unit"], "value": d["Result"], "status": str(d["Disclosure Status"] or ""),
                "page": d["Page No."], "quote": d["Excerpt / Quote"], "note": d["Boundary note"], "check": str(d["AI check"] or ""),
                "disclosed": str(d["Disclosure Status"] or "").startswith("Disclosed")}
        for (t, y), rows_ in byyear.items():
            out.setdefault(t, {})[y] = rows_; files.setdefault(t, {})[y] = pathlib.Path(f).name
    # values a page check found to be misread: kept out of every chart, with the reason (companies.json "rejected")
    C = json.loads((TAX / "companies.json").read_text())
    for t, years in C.get("rejected", {}).items():
        for y, ids in years.items():
            for k, why in ids.items():
                r = out.get(t, {}).get(int(y), {}).get(k)
                if r: r.update(disclosed=False, status="Rejected on page check", note=why)
    return out, files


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


def docinfo(C, tk, y):
    """(url, pages) of a company's report for a year, from companies.json."""
    e = C["companies"][tk]; d = e.get("docs", {}).get(str(y))
    if d: return d[0], d[1]
    return (e["url"], e["pages"]) if y == PEER_YEAR else (None, None)


def build_company(t, qc, C, peers, reading, allyears):
    q = qc[t]; name = C["companies"][t]["name"]; series = allyears[t]; yrs = sorted(series)
    Y = max(yrs); YEAR = Y
    url, _ = docinfo(C, t, Y)
    doc = f"Sustainability Report {Y}"
    used, charts = {}, []
    def src(chart, k, tk=t, y=None):
        y = y or (Y if tk == t else PEER_YEAR); rows_ = allyears[tk][y]
        p = rows_[k]["page"] if k in rows_ and rows_[k]["disclosed"] else None
        if p: used.setdefault(chart, {}).setdefault((tk, y), set()).add(int(p))
    def cite(chart, d, page): used.setdefault(chart, {}).setdefault(("doc", d), set()).add(int(page))
    def sources(chart):
        out = []
        for key, pages in used.get(chart, {}).items():
            pages = sorted(pages)
            if key[0] == "doc":
                label, u, _ = reading["documents"][key[1]]; out.append((f"{label}, p. {', '.join(map(str, pages))}", u, pages[0], "0" + label[::-1]))
            else:
                tk, y = key; u, _ = docinfo(C, tk, y); who = "" if tk == t else C["companies"][tk]["name"] + ": "
                out.append((f"{who}Sustainability Report {y}, p. {', '.join(map(str, pages))}", u, pages[0], ("1" if tk == t else "2") + tk + str(9999 - y)))
        out.sort(key=lambda x: x[3])
        return [{"label": l, "url": f"{u}#page={p}" if u else None} for l, u, p, _ in out]
    def add(c): c["sources"] = sources(c["id"]); c.setdefault("caveat", None); charts.append(c)
    def row(chart, k):
        r = q[k]; src(chart, k) if r["disclosed"] else None
        quote = cut(r["quote"]) if r["disclosed"] and r["quote"] else None
        if k == "G07" and quote:                        # the role, not the person: a quote from an organisation chart starts with the holder's name
            first = clean(r["value"]).split(";")[0].strip(); i = quote.rfind(first)
            if i > 0: quote = quote[i:]
        return {"id": k, "name": G07_NAME if k == "G07" else r["name"], "answer": answer(k, r), "quote": quote,
                "ref": f"{doc}, p. {r['page']}" if r["disclosed"] and r["page"] else None}

    emp, perm, fixed, outs = num(q, "G10"), num(q, "J01"), num(q, "J02"), num(q, "J03")
    women, wmgmt, train = num(q, "I01"), num(q, "I02"), num(q, "T01")
    applicable = [k for k in q if k not in NOT_APPLICABLE]
    disclosed = sum(1 for k in applicable if q[k]["disclosed"])
    green = sum(1 for k in GREEN_OWN if q[k]["disclosed"])
    def dcount(tk, y=None):
        rows_ = allyears[tk][y or PEER_YEAR]; return sum(1 for k in rows_ if k not in NOT_APPLICABLE and rows_[k]["disclosed"])
    med = statistics.median(dcount(p) for p in peers)
    in_peers = t in peers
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
        if not in_peers: return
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
        e, o = num(allyears[p][PEER_YEAR], "G10"), num(allyears[p][PEER_YEAR], "J03"); return o / (e + o) * 100 if e and o is not None else None
    peer("peer_outsourced", f"Outsourced and contractor workers as a share of all workers, {PEER_YEAR}", "% of all workers", oshare,
         "Workers who are not employees divided by employees plus those workers, each as printed in the company's own report. The categories counted as not employees differ between reports (outsourced staff, subcontractors, business partners).",
         ["J03", "G10"], ["investor"], lambda v, r, n: f"{name}: {pc(v)}, {'the highest' if r == 1 else 'the lowest' if r == n else f'number {r}'} of the {n} companies that print the figure.", badge="Calculated")
    peer("peer_women", f"Women as a share of employees, {PEER_YEAR}", "% of employees", lambda p: num(allyears[p][PEER_YEAR], "I01"),
         "Women as a share of total employees, as printed or calculated from the report's own gender table. A basis in brackets marks a figure that covers part of the workforce.",
         "I01", ["workforce"], lambda v, r, n: f"{name}: {pc(v)}, number {r} of {n}.")
    peer("peer_women_mgmt", f"Women as a share of management, {PEER_YEAR}", "% of management", lambda p: num(allyears[p][PEER_YEAR], "I02"),
         "Women as a share of management positions. Mid-level and above counts as management; most figures are calculated from the report's table of employees by level and gender.",
         "I02", ["workforce"], lambda v, r, n: f"{name}: {pc(v)}, number {r} of {n}.", caveat="The levels each report counts as management are not the same.")
    peer("peer_training", f"Training hours per employee, {PEER_YEAR}", "Hours per employee", lambda p: num(allyears[p][PEER_YEAR], "T01"),
         "Average training hours per employee in the year, as printed. A basis in brackets marks a report that divides by the employees who were trained, not by all employees, which gives a higher figure.",
         "T01", ["workforce"], lambda v, r, n: f"{name}: {v:g} hours, number {r} of {n}.")
    peer("peer_disclosure", f"Datapoints the {PEER_YEAR} report discloses, of {len(applicable)}", "Datapoints", lambda p: float(dcount(p)),
         f"Of the {len(applicable)} datapoints that apply outside banking, the number for which the reading found a figure, a yes or no, or a described policy on a page of the report. Not found is not the same as absent: every gap is still to be confirmed by a reviewer.",
         "G10", ["investor", "disclosure"], lambda v, r, n: f"{name}: {v:.0f} of {len(applicable)}. The median of the {n} companies is {med:g}.")
    if in_peers: used.pop("peer_disclosure", None); charts[-1]["sources"] = []
    added = [C["companies"][p]["name"] for p in peers if any(r["check"] == "ADDED" for r in qc[p].values())]
    if added and in_peers: charts[-1]["caveat"] = f"The count for {' and '.join(added)} includes datapoints added from a longer reading of the report; the others rest on the first reading alone. " + charts[-1]["caveat"]

    # ---- tables
    def table(cid, title, keys, method, lenses, caveat=None):
        add({"id": cid, "title": title, "kind": "table", "unit": "", "x": [], "series": [], "method": method, "rows": [row(cid, k) for k in keys], "lenses": lenses, "caveat": caveat})
    g7 = q["G07"]
    table("greenjobs", "What the report says about green jobs", GREEN,
          "The datapoints that ask about green jobs directly. A job counts as labelled green only when the report itself uses the term (green jobs, green skills, green workforce, or the Indonesian equivalents). The row of matching roles is SANARA's match of roles the report names against the national list of green occupations (Peta Okupasi Nasional Green Jobs, KKNI, 2022); a role named only as a training or certification topic is not a job the company has.",
          {k: {"reading": f"{green} of {len(GREEN_OWN)} green-jobs datapoints are disclosed by the company. " + ("The report labels no job or headcount as green. " if not q["G08"]["disclosed"] else "")
                           + ("SANARA matched roles the report names to the national list of green occupations; the company does not call them green." if g7["disclosed"] else "No role the report names matches the national list of green occupations.")} for k in ("workforce", "disclosure")},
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
        {"label": "Datapoints disclosed", "value": f"{disclosed} of {len(applicable)}", "note": (f"median of {len(peers)} coal companies: {med:g}" if in_peers else f"{Y} report"), "lens": "disclosure"},
        {"label": "Green-jobs datapoints disclosed", "value": f"{green} of {len(GREEN_OWN)}", "note": "no job is labelled green" if not q["G08"]["disclosed"] else "", "lens": "disclosure"},
    ]
    held = [{"item": "Injury rates, wage ratios and turnover ranked across companies", "why": "The reports print these on different bases: injury rates per 1,000,000 or 200,000 hours, entry wages as a ratio or a percentage by region, turnover with or without contracts that ended. They are shown company by company until each is put on one basis."},
            {"item": "Green workforce by tier", "why": "Counting workers in coal, in non-coal businesses and in roles on the national green occupation list needs headcount by business or site. Where a report does not print it, no tier is estimated."}]
    documents = [{"label": f"Sustainability Report {y}", "url": docinfo(C, t, y)[0], "pages": docinfo(C, t, y)[1]} for y in sorted(yrs, reverse=True)]
    years = [min(yrs), Y]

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
        years = [min(2022, min(yrs)), Y]
        documents = [{"label": v[0], "url": v[1], "pages": v[2]} for v in D.values()]
    else:
        held.append({"item": "The transition module" if len(yrs) > 1 else "Trends over several years and the transition module", "why": "Closure plans, non-coal revenue, renewable capacity, collective agreements and local hiring have been read for Indika Energy only." if len(yrs) > 1 else
                     f"Only the {Y} report has been read for this company. The transition datapoints (closure plans, non-coal revenue, renewable capacity, collective agreements, local hiring) have been read for Indika Energy only."})

    trends(t, series, yrs, bool(reading), add, used, lens_charts, C)
    regional(t, name, emp, outs, YEAR, add, charts, lens_charts)
    ids = {c["id"] for c in charts}
    today = datetime.date.today()
    return {"company": {"ticker": t, "name": name, "industry": C["companies"][t].get("industry", "Coal mining")}, "years": years, "updated": f"{today.day} {MONTHS[today.month - 1]} {today.year}", "definitions": "2.1 draft",
            "lenses": [{"key": k, "name": n, "question": qn, "charts": [c for c in lens_charts[k] if c in ids]} for k, n, qn in LENSES],
            "headline": headline, "charts": charts, "heldBack": held, "documents": documents}

REGIONAL = pathlib.Path("lib/wgj/regional.json")
GEM_SRC = {"label": "Global Energy Monitor, Global Coal Mine Tracker (August 2026) and Global Energy Ownership Tracker (November 2026), CC BY 4.0",
           "url": "https://globalenergymonitor.org/projects/global-coal-mine-tracker/"}
BPS_SRC = {"label": "BPS-Statistics Indonesia, Sakernas: employed population by district and by province and sector (WebAPI)", "url": "https://webapi.bps.go.id/developer/"}


def regional(t, name, emp, outs, YEAR, add, charts, lens_charts):
    """Two charts from outside the report: GEM's estimate of the workforce at the company's mines, and how much of the
    work in each district those mines account for (GEM workforce over BPS employment)."""
    if not REGIONAL.exists(): return
    R = json.loads(REGIONAL.read_text()); c = R["companies"].get(t)
    if not c or not c["operatingMines"]:
        return
    gross, eq = c["workforceGross"], c["workforceEquity"]
    x, vals = [], []
    if emp: x.append(f"Employees, {YEAR} report"); vals.append(emp)
    if outs: x.append(f"Contractor workers, {YEAR} report"); vals.append(outs)
    x.append("Workers at its mines, GEM estimate"); vals.append(gross)
    est = f"{c['estimatedMines']} of {c['operatingMines']} operating mines carry a GEM model estimate rather than a reported figure" if c["estimatedMines"] else "every mine's figure is reported, not modelled"
    miss = f"; {c['missingWorkforce']} mine{'s' if c['missingWorkforce'] > 1 else ''} with no figure" if c["missingWorkforce"] else ""
    reported = (emp or 0) + (outs or 0)
    txt = (f"GEM puts {n0(gross)} people at the {c['operatingMines']} operating mines {name} has a stake in ({n0(eq)} at its equity share); "
           f"the report counts {n0(reported)} employees and contractor workers.") if reported else f"GEM puts {n0(gross)} people at the {c['operatingMines']} operating mines {name} has a stake in ({n0(eq)} at its equity share)."
    add({"id": "gem_workforce", "title": "The report's workforce against an outside estimate of the workforce at its mines", "kind": "hbars", "unit": "People",
         "x": x, "series": [{"key": "x", "label": "People", "slot": 1, "values": vals}], "badge": "Outside estimate",
         "method": "GEM's Global Coal Mine Tracker gives a workforce size for each mine: everyone working at the mine, whoever employs them, reported where a source exists and otherwise estimated by GEM's model. Mines are linked to the company through GEM's ownership paths; the GEM bar is the total for operating mines the company holds any share of. The report's figures are its own year-end employees and workers who are not employees.",
         "lenses": {"investor": {"reading": txt}, "workforce": {"reading": txt}},
         "caveat": f"Not like for like: GEM counts people at mine sites only, the report counts its whole group (offices, logistics, non-coal businesses) and may count contractor workers on another basis. In GEM's figures {est}{miss}."})
    charts[-1]["sources"] = [GEM_SRC]
    ds = sorted([d for d in c["districts"] if d["share"] is not None], key=lambda d: -d["share"])[:8]
    if ds:
        top = ds[0]
        txt2 = f"Coal mines in {top['name']} employ about {pc(top['share'], 1)} of everyone working in the district; {name}'s mines there account for {n0(top['workforce'])} of those workers."
        add({"id": "district_exposure", "title": "How much of the work in each district comes from coal mines", "kind": "hbars", "unit": "% of district employment",
             "x": [f"{d['name']} ({d['province'].title()})" for d in ds], "series": [{"key": "x", "label": "% of district employment", "slot": 1, "values": [d["share"] for d in ds]}],
             "badge": "Calculated",
             "method": f"For each district where the company has an operating mine: the GEM workforce of all operating coal mines in the district (any owner) divided by everyone employed in the district in BPS's Sakernas ({R['source']['bps']['employedYear']}). A mine listed in several districts is split evenly between them.",
             "lenses": {"investor": {"reading": txt2}, "workforce": {"reading": txt2}},
             "caveat": "GEM's mine workforce is partly modelled, and some mine workers live outside the district, so the share is an indication of dependence, not a count of local jobs."})
        charts[-1]["sources"] = [GEM_SRC, BPS_SRC]
    for k in ("investor", "workforce"):
        lens_charts[k] += [i for i in ("gem_workforce", "district_exposure") if i not in lens_charts[k]]


def trends(t, series, yrs, has_reading, add, used, lens_charts, C):
    """Time series from the 50-datapoint readings of each year's report. Nothing is filled in between years: a year whose report
    does not print a figure is left empty. A company with a longer reading keeps its own series and gets the disclosure count only."""
    if len(yrs) < 2: return
    X = [str(y) for y in yrs]
    BASIS = "Each year as that year's report prints it. A report can change what it counts from one year to the next (all employees or permanent employees only, the group or the parent company); the figures table shows each value with its page."
    def tsrc(chart, k, y):
        r = series[y].get(k)
        if r and r["disclosed"] and r["page"]: used.setdefault(chart, {}).setdefault((t, y), set()).add(int(r["page"]))
    def col(chart, k):
        out = []
        for y in yrs:
            v = num(series[y], k)
            out.append(None if v is None else round(v, 2))
            if v is not None: tsrc(chart, k, y)
        return out
    def pts(vals): return [(y, v) for y, v in zip(yrs, vals) if v is not None]
    def enough(*cols): return any(len(pts(c)) >= 2 for c in cols)
    def span(vals, f):
        p = pts(vals); (y0, a), (y1, b) = p[0], p[-1]
        return f"{f(b)} in {y1}, against {f(a)} in {y0}"
    def lens(*keys, **kw): return {k: dict(kw) for k in keys}
    def put(cid, where):
        for k in where: lens_charts[k].append(cid)

    if not has_reading:
        perm, fixed, outs = col("ts_workers", "J01"), col("ts_workers", "J02"), col("ts_workers", "J03")
        if enough(perm, fixed, outs):
            r = {"reading": "; ".join(filter(None, [f"Outsourced and contractor workers: {span(outs, n0)}" if len(pts(outs)) >= 2 else None,
                                                    f"permanent employees: {span(perm, n0)}" if len(pts(perm)) >= 2 else None])) + "."}
            add({"id": "ts_workers", "title": "Employees by contract, and workers who are not employees", "kind": "stack", "unit": "People", "x": X,
                 "series": [{"key": "perm", "label": "Permanent employees", "slot": 1, "values": perm},
                            {"key": "fixed", "label": "Fixed-term employees", "slot": 2, "values": fixed},
                            {"key": "out", "label": "Outsourced and contractor workers", "slot": 3, "values": outs}], "totalOf": ["perm", "fixed"],
                 "method": "Year-end headcount as printed in each year's report. The number beside the bar is employees (permanent plus fixed-term); workers who are not employees are shown on top as +n and are not employees. A year with no bar for a group means the report does not print it.",
                 "lenses": {"investor": dict(r, emph=["out"]), "workforce": dict(r, emph=["perm", "fixed"])},
                 "caveat": " ".join(filter(None, [C.get("breaks", {}).get(t, {}).get("ts_workers"), BASIS]))})
            put("ts_workers", ["investor", "workforce"])
        emp = col("ts_outsourced", "G10")
        share = [round(o / (e + o) * 100, 1) if o is not None and e else None for e, o in zip(emp, outs)]
        if len(pts(share)) >= 2:
            for y, v in zip(yrs, share):
                if v is not None: tsrc("ts_outsourced", "J03", y)
            add({"id": "ts_outsourced", "title": "Outsourced and contractor workers as a share of all workers", "kind": "line", "unit": "% of all workers", "x": X,
                 "series": [{"key": "s", "label": "% of all workers", "slot": 3, "values": share}], "badge": "Calculated",
                 "method": "Workers who are not employees divided by employees plus those workers, each as printed in the same year's report. Not calculated for a year missing either figure.",
                 "lenses": lens("investor", reading=f"{span(share, lambda v: pc(v))}."), "caveat": BASIS})
            put("ts_outsourced", ["investor"])
        w, wm = col("ts_women", "I01"), col("ts_women", "I02")
        if enough(w, wm):
            add({"id": "ts_women", "title": "Women in the workforce and in management", "kind": "line", "unit": "%", "x": X,
                 "series": [{"key": "all", "label": "Women, % of employees", "slot": 1, "values": w},
                            {"key": "mgmt", "label": "Women, % of management", "slot": 2, "values": wm}],
                 "method": "As printed, or calculated from the report's own table of employees by gender and level. Mid-level and above counts as management.",
                 "lenses": lens("workforce", reading="; ".join(filter(None, [f"Women: {span(w, lambda v: pc(v))}" if len(pts(w)) >= 2 else None,
                                                                             f"in management: {span(wm, lambda v: pc(v))}" if len(pts(wm)) >= 2 else None])) + "."), "caveat": BASIS})
            put("ts_women", ["workforce"])
        tr = col("ts_training", "T01")
        if enough(tr):
            add({"id": "ts_training", "title": "Training hours per employee", "kind": "bars", "unit": "Hours per employee", "x": X,
                 "series": [{"key": "h", "label": "Hours per employee", "slot": 1, "values": tr}],
                 "method": "Average training hours per employee, as printed. Some reports divide by employees trained rather than all employees.",
                 "lenses": lens("workforce", reading=f"{span(tr, lambda v: f'{v:g} hours')}."), "caveat": BASIS})
            put("ts_training", ["workforce"])
        to = col("ts_turnover", "P01")
        odd = [(y, v) for y, v in zip(yrs, to) if v is not None and v > 100]   # a rate above 100% is a misread or a different measure: held out of the line, listed under checks
        to = [None if v is not None and v > 100 else v for v in to]
        if enough(to):
            add({"id": "ts_turnover", "title": "Employee turnover", "kind": "line", "unit": "% of employees", "x": X,
                 "series": [{"key": "t", "label": "Turnover", "slot": 1, "values": to}],
                 "method": "Turnover rate as printed. Reports differ on whether contracts that ended count as turnover.",
                 "lenses": lens("investor", "workforce", reading=f"{span(to, lambda v: pc(v, 2))}."), "caveat": BASIS})
            put("ts_turnover", ["investor", "workforce"])
        fe, fc = col("ts_fatal", "J04a"), col("ts_fatal", "J04b")
        if enough(fe, fc):
            def tally(vals, who):
                pp = pts(vals)
                return f"{sum(v for _, v in pp):g} {who} fatalities in the {len(pp)} reports that print the figure" if pp else f"no report prints {who} fatalities"
            fat_text = tally(fc, "contractor").capitalize() + "; " + tally(fe, "employee") + "."
            add({"id": "ts_fatal", "title": "Work-related fatalities", "kind": "bars", "unit": "Lives", "x": X,
                 "series": [{"key": "emp", "label": "Employees", "slot": 1, "values": fe}, {"key": "con", "label": "Contractors", "slot": 2, "values": fc}],
                 "method": "Fatalities as printed, employees and contractors separately. An empty year means the report gives no figure for that group, not zero.",
                 "lenses": lens("investor", "workforce", emph=["con"], reading=fat_text), "caveat": BASIS})
            put("ts_fatal", ["investor", "workforce"])
        # checks: totals and large moves
        arith, moves = [], []
        for y in yrs:
            a, b, e = num(series[y], "J01"), num(series[y], "J02"), num(series[y], "G10")
            if None not in (a, b, e):
                for k in ("J01", "J02", "G10"): tsrc("ts_checks", k, y)
                arith.append({"name": "Permanent plus fixed-term, against total employees", "year": y, "result": "Ties" if abs(a + b - e) < 0.5 else "Does not tie",
                              "detail": f"{n0(a)} + {n0(b)} = {n0(a + b)}; total printed {n0(e)}"})
        for y, v in odd:
            tsrc("ts_checks", "P01", y)
            moves.append({"name": "Employee turnover", "year": y, "detail": f"{v:g}% printed for {y}. A rate above 100% is not plotted: it is likely a different measure or a misprint, and needs a reading of the page."})
        for k, label in (("G10", "Total employees"), ("J03", "Outsourced and contractor workers"), ("I01", "Women, % of employees"), ("I02", "Women, % of management"), ("P01", "Employee turnover"), ("T01", "Training hours per employee")):
            p = pts([None if k == "P01" and (y, num(series[y], k)) in odd else num(series[y], k) for y in yrs])
            for (y0, a), (y1, b) in zip(p, p[1:]):
                if a and abs(b / a - 1) >= 0.5:
                    tsrc("ts_checks", k, y0); tsrc("ts_checks", k, y1)
                    moves.append({"name": label, "year": y1, "detail": f"{b:,.2f}".rstrip("0").rstrip(".") + f" in {y1} against " + f"{a:,.2f}".rstrip("0").rstrip(".") + f" in {y0}: a change of {pc((b / a - 1) * 100, 0)}. A change this large often means the report counted differently."})
        if arith or moves:
            ok = sum(1 for a in arith if a["result"] == "Ties")
            add({"id": "ts_checks", "title": "Do the workforce figures hold together across years?", "kind": "checks", "unit": "", "x": [], "series": [], "figUnit": "as printed",
                 "arith": arith, "conflicts": [], "restated": moves, "notes": [],
                 "method": "Arithmetic: permanent plus fixed-term employees set against the printed total for the same year. Large moves: a figure that changes by half or more from one report to the next, listed under restated. Neither says which figure is right.",
                 "lenses": lens("disclosure", reading=" ".join(filter(None, [f"{ok} of {len(arith)} yearly totals tie." if arith else None,
                                                                            f"{len(moves)} year-on-year moves of half or more." if moves else "No year-on-year move of half or more."])))})
            put("ts_checks", ["disclosure"])

    counts = [sum(1 for k in series[y] if k not in NOT_APPLICABLE and series[y][k]["disclosed"]) for y in yrs]
    green = [sum(1 for k in GREEN_OWN if k in series[y] and series[y][k]["disclosed"]) for y in yrs]
    applicable = len([k for k in series[yrs[-1]] if k not in NOT_APPLICABLE])
    add({"id": "ts_disclosure", "title": f"Datapoints each year's report discloses, of {applicable}", "kind": "bars", "unit": "Datapoints", "x": X,
         "series": [{"key": "all", "label": "All datapoints", "slot": 1, "values": counts}, {"key": "green", "label": "Green-jobs datapoints", "slot": 3, "values": green}],
         "method": "For each year's report, the number of datapoints for which the reading found a figure, a yes or no, or a described policy. Not found is not the same as absent.",
         "lenses": lens("disclosure", reading=f"{counts[-1]} in {yrs[-1]} against {counts[0]} in {yrs[0]}. Green-jobs datapoints: {green[-1]} in {yrs[-1]}.")})
    lens_charts["disclosure"].append("ts_disclosure")


def main():
    C = json.loads((TAX / "companies.json").read_text()); peers = C["peers"]
    allyears, files = load_all()
    tickers = [t for t in C["companies"] if t in allyears]
    for t in peers: assert PEER_YEAR in allyears.get(t, {}), f"{t} has no {PEER_YEAR} reading"
    qc = {t: allyears[t][max(allyears[t])] for t in tickers}
    readings = {}
    for t in tickers:
        rp = TAX / "readings" / f"{t}.json"
        if not rp.exists(): continue
        readings[t] = json.loads(rp.read_text())
        # datapoints the 50-datapoint reading did not find and the longer reading did: added, and counted as added
        for k, o in readings[t].get("added", {}).items():
            if not qc[t][k]["disclosed"]:
                qc[t][k].update({"value": o["value"], "status": "Disclosed – quantitative", "page": o["page"], "quote": o["quote"], "check": "ADDED", "disclosed": True})
    out = {t: build_company(t, qc, C, peers, readings.get(t), allyears) for t in tickers}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for t, a in out.items():
        print(f"{t}: years {sorted(allyears[t])}; {len(a['charts'])} charts; lenses {[len(l['charts']) for l in a['lenses']]}")


if __name__ == "__main__":
    main()
