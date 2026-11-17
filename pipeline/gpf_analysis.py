"""Green Project Financing: the analysis layer. One calculation, several views.

Every derived indicator is computed here, once, from the primary figures the pilot run chose. The site draws the same
charts for every reader; a lens (lending, funding, sustainability, disclosure) only changes which series are emphasised,
which numbered marks are drawn on the chart and the sentence under it. Mark texts are built from the figures, so they
cannot drift from the data. Marks state what the reports print; they do not judge it.

Called by gpf_run.py after the documents are combined; writes lib/gpf/analysis.json.
"""
import json, pathlib
import re

LENSES = [("lending", "Lending", "Is this a real business line, and what does it do to the loan book?"),
          ("funding", "Funding", "What did the bank raise, on what terms, and where did the money go?"),
          ("sustainability", "Sustainability", "What is inside the green figure, and what sits on the other side?"),
          ("disclosure", "Disclosure quality", "How far do the reports agree with themselves and with each other?")]
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"], 1)}


def n0(x): return f"{x:,.0f}"
def n1(x): return f"{x:,.1f}"
def n2(x): return f"{x:,.2f}"
def pct(x, d=1): return f"{x:.{d}f}%"


def date_key(s):
    m = re.search(r"(?:(\d{1,2})\s+)?([A-Za-z]+)\s+(20\d\d)", s or "")
    if not m or m.group(2).lower() not in MONTHS: return None
    return (int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1) or 0))


NUM = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"]
def vs(a, b): return "up from" if a > b else "down from" if a < b else "the same as"                 # a now, b before
def moved(a, b): return "grew" if b > a else "fell" if b < a else "did not change"                    # a before, b now
def rose(a, b): return "rose" if b > a else "fell" if b < a else "was unchanged"
def grew(x, d=1): return f"grew {pct(x, d)}" if x >= 0 else f"fell {pct(-x, d)}"

# green categories 1 to 10: a short label and a colour slot that stays with the category whatever company is drawn
CATS = {"KC04": ("Natural resources and land use", 1, "land use"), "KC01": ("Renewable energy", 2, "renewable energy"), "KC09": ("Eco-efficient products", 3, "eco-efficient products"),
        "KC06": ("Clean transportation", 4, "clean transportation"), "KC10": ("Green buildings", 5, "green buildings"), "KC07": ("Water and wastewater", 6, "water and wastewater"),
        "KC02": ("Energy efficiency", 7, "energy efficiency"), "KC03": ("Pollution prevention", 8, "pollution prevention"),
        "KC05": ("Biodiversity conservation", 8, "biodiversity conservation"), "KC08": ("Climate change adaptation", 8, "climate change adaptation"),
        "KC11": ("Other green categories", 8, "other green activities")}


def build(ctx, dmap, result, company):
    """company: one entry of taxonomy/green-financing/companies.json plus its ticker. Every chart is drawn only when its figures were read."""
    rows, snaps, checks, top = ctx["rows"], ctx["snaps"], ctx["checks"], ctx["top"]
    DOC_URL = {k: tuple(v) for k, v in (company.get("documents") or {}).items()}
    def located(dp): return any(r["id"] == dp and r.get("statement") and r["statement"]["state"] == "ok" for b in result["blocks"] for r in b["rows"]) or any(P(dp, y) for y in range(2015, top + 1))
    used = {}                                                            # chart id -> set of (doc label, page)

    def P(dp, y):
        r = rows.get((dp, y)); return r["primary"] if r and r["primary"] else None

    def V(dp, y, chart=None):
        p = P(dp, y)
        if p is None or p.get("norm") is None: return None
        if chart: used.setdefault(chart, set()).add((p["src"], p["page"]))
        return p["norm"]

    def flagged(dp, y): return bool(rows.get((dp, y)) and any(f.startswith(("printed differently", "in a failed check")) for f in rows[(dp, y)]["flags"]))

    def sources(chart):
        by = {}
        for src, page in used.get(chart, ()): by.setdefault(src, set()).add(page)
        out = []
        for src in sorted(by, key=lambda s: (-int(re.search(r"20\d\d", s).group()), s)):
            name, url = DOC_URL.get(src, (src, None)); pages = sorted(by[src])
            out.append({"label": f"{name}, p. {', '.join(map(str, pages))}", "url": (url + f"#page={pages[0]}") if url and url.endswith(tuple("0123456789")) else url})
        return out

    Y = list(range(2020, top + 1))
    cats = [f"KC{n:02d}" for n in range(1, 13)]
    gn = ctx.get("greenCats", 10); gcats = cats[:gn]              # the green categories as this bank's own printed portfolios group them
    L = {}; green = {}; ex_land = {}
    for y in Y:
        sf, sh = V("SF01", y), V("SF03", y)
        if sf and sh: L[y] = sf / (sh / 100)
        g = [V(c, y) for c in gcats]
        if all(v is not None for v in g):
            green[y] = sum(g); ex_land[y] = green[y] - V("KC04", y)
    charts = []; held = []

    def lens(**k): return {a: b for a, b in k.items() if b is not None and b != ""}
    def pin(x, series, text): return {"x": str(x), "series": series, "text": text}
    def chart(cid, title, kind, unit, x, series, method, lenses, caveat=None, extra=None):
        for l in lenses.values():
            l["pins"] = [p for p in l.get("pins", []) if p]
            for i, p in enumerate(l["pins"], 1): p["n"] = i
        c = {"id": cid, "title": title, "kind": kind, "unit": unit, "x": [str(v) for v in x], "series": series, "method": method, "lenses": lenses,
             "caveat": caveat, "sources": sources(cid)}
        if extra: c.update(extra)
        charts.append(c)

    # ------------------------------------------------------------------ 1 growth
    yg = [y for y in Y if V("SF01", y) and y in L]
    if len(yg) >= 3:
        b = yg[0]; sf = {y: V("SF01", y, "growth") for y in yg}; [V("SF03", y, "growth") for y in yg]
        isf = {y: sf[y] / sf[b] * 100 for y in yg}; il = {y: L[y] / L[b] * 100 for y in yg}
        t = yg[-1]; gsf = (sf[t] / sf[yg[-2]] - 1) * 100; gl = (L[t] / L[yg[-2]] - 1) * 100
        gap = [str(y) for y in range(int(b) + 1, int(t)) if str(y) not in [str(v) for v in yg]]
        span = f"In {t}" if int(yg[-2]) == int(t) - 1 else f"From {yg[-2]} to {t}"     # a year with no usable share is skipped; say so rather than call a two-year change annual
        chart("growth", f"Sustainable financing and total loans, {b} = 100", "line", f"Index, {b} = 100", yg,
              [{"key": "sf", "label": "Sustainable financing", "slot": 1, "values": [round(isf[y], 1) for y in yg]},
               {"key": "loans", "label": "Total loans (implied)", "slot": 2, "values": [round(il[y], 1) for y in yg]}],
              "Sustainable financing is the printed KKUB total. Total loans = KKUB total / (KKUB share of total loans / 100), both as printed. Each series is divided by its own first year and multiplied by 100.",
              {"lending": lens(emph=["sf", "loans"], pins=[pin(t, "sf", f"{span} sustainable financing {grew(gsf)}."), pin(t, "loans", f"{span} total loans {grew(gl)}.")],
                               reading=(f"From {b} to {t}, sustainable financing grew {pct(isf[t] - 100, 0)} and total loans {pct(il[t] - 100, 0)}." if isf[t] >= 100 and il[t] >= 100 else
                                        f"From {b} to {t}, sustainable financing {grew(isf[t] - 100, 0)} and total loans {grew(il[t] - 100, 0)}.")),
               "disclosure": lens(emph=["loans"], pins=[pin(t, "loans", "Total loans are not printed beside the sustainable figure. They are implied from the bank's own share of total loans.")],
                                  reading="The denominator of the share is not printed in the sustainability reports and is worked out here from the share itself.")},
              caveat=(f"{', '.join(gap)} not drawn: the share of total loans for {'that year' if len(gap) == 1 else 'those years'} is held or not located, so total loans cannot be implied." if gap else None))

    # ------------------------------------------------------------------ 2 share
    ys = [y for y in Y if V("SF03", y)]
    if len(ys) >= 3:
        sh = {y: V("SF03", y, "share") for y in ys}
        gs = {y: (V("SF04", y, "share") / L[y] * 100) if V("SF04", y) and y in L else None for y in ys}
        xs = {y: (ex_land[y] / L[y] * 100) if y in ex_land and y in L else None for y in ys}
        [V(c, y, "share") for c in gcats for y in ex_land]
        peak = max(ys, key=lambda y: sh[y]); t = ys[-1]; fx = next((y for y in ys if xs[y] is not None), None)
        chart("share", "Share of total loans", "line", "% of total loans", ys,
              [{"key": "sust", "label": "Sustainable financing", "slot": 1, "values": [round(sh[y], 2) for y in ys]},
               {"key": "green", "label": "Green portfolio", "slot": 3, "values": [None if gs[y] is None else round(gs[y], 2) for y in ys]},
               {"key": "exland", "label": "Green outside land use", "slot": 2, "values": [None if xs[y] is None else round(xs[y], 2) for y in ys]}],
              "Sustainable financing: the share as printed. Green portfolio = printed green portfolio / implied total loans. Green outside land use = (sum of green categories 1 to " + str(gn) + " - natural resources and land use) / implied total loans.",
              {"lending": lens(emph=["sust"], pins=[pin(peak, "sust", f"The share peaked at {pct(sh[peak])} in {peak}."), peak != t and pin(t, "sust", f"{pct(sh[t])} in {t}.")],
                               reading=(f"Sustainable financing was {pct(sh[t])} of total loans in {t}, down from {pct(sh[peak])} in {peak}, because total loans grew faster." if peak != t else
                                        f"Sustainable financing was {pct(sh[t])} of total loans in {t}, the highest of the years read.")),
               "sustainability": lens(emph=["green", "exland"], pins=[xs[t] is not None and pin(t, "exland", f"Green lending outside the land use category is {pct(xs[t])} of loans in {t}" + (f", {vs(xs[t], xs[fx])} {pct(xs[fx])} in {fx}." if fx and fx != t else ".")),
                                                                         gs[t] is not None and pin(t, "green", f"The green portfolio is {pct(gs[t])} of loans.")],
                                      reading=(f"Of the {pct(sh[t])} sustainable share in {t}, the green portfolio is {pct(gs[t])} of loans and green lending outside the land use category is {pct(xs[t])}." if xs[t] is not None and gs[t] is not None else ""))})

    # ------------------------------------------------------------------ 3 composition of the green book
    yc = sorted(green)
    drawn = sorted((k for k in gcats if any(V(k, y) for y in yc)), key=lambda k: (CATS[k][1], k))
    rest_c = [k for k in drawn if k == "KC11"]; drawn = [k for k in drawn if k != "KC11"]      # category 11 is itself "other": it is drawn in the combined series
    if len(drawn) + bool(rest_c) > 8:                                    # eight colours: the smallest categories beyond seven are drawn as one
        keep = sorted(drawn, key=lambda k: -(V(k, yc[-1]) or 0))[:7]; rest_c += [k for k in drawn if k not in keep]; drawn = [k for k in drawn if k in keep]
    if rest_c: rest_c += [k for k in drawn if CATS[k][1] == 8]; drawn = [k for k in drawn if CATS[k][1] != 8]      # the combined series takes the eighth colour
    CAT = [(k, CATS[k][0], CATS[k][1]) for k in drawn]
    big_c = max(drawn, key=lambda k: V(k, yc[-1]) or 0) if drawn and yc else None
    if len(yc) >= 2 and big_c:
        t, f = yc[-1], yc[0]; absent = gn - len(drawn) - len(rest_c)
        conc = {y: (V(big_c, y, "composition") or 0) / green[y] * 100 for y in yc}
        [V(c, y, "composition") for c in gcats for y in yc]
        c1 = next((c for c in checks if c["id"] == "C1" and c["ok"] is False), None)
        fu = V("FU01", t, "composition")
        gb = [(y, V("KC10", y)) for y in yc]; jump = next(((a, b) for a, b in zip(gb, gb[1:]) if a[1] is not None and b[1] and b[1] > 20 * max(a[1], 1)), None)
        chart("composition", "The green book by category", "stack", "IDR trillion", yc,
              [{"key": k, "label": lab, "slot": slot, "values": [round((V(k, y) or 0) / 1000, 2) for y in yc]} for k, lab, slot in CAT]
              + ([{"key": "rest", "label": "Other green categories", "slot": 8, "values": [round(sum(V(k, y) or 0 for k in rest_c) / 1000, 2) for y in yc]}] if rest_c else []),
              f"Outstanding loans in green categories 1 to {gn} of the official Sustainable Business Activity Categories, as printed, in IDR trillion."
              + (" The bank's printed green and social portfolios tie to this grouping: category 11, other environmentally friendly activities, is counted in its "
                 + ("green" if gn == 11 else "social") + " portfolio." if ctx.get("greenTied") else "")
              + (f" {NUM[absent]} {'category is' if absent == 1 else 'categories are'} printed as a dash in every year and {'is' if absent == 1 else 'are'} not drawn." if absent else ""),
              {"lending": lens(emph=[big_c], pins=[pin(t, big_c, f"{CATS[big_c][0]} is {pct(conc[t], 0)} of the green book in {t} ({pct(conc[f], 0)} in {f}).")],
                               reading=f"One category makes up {pct(conc[t], 0)} of the green book in {t}, {vs(conc[t], conc[f])} {pct(conc[f], 0)} in {f}."),
               "sustainability": lens(emph=[k for k, _, _ in CAT if k != "KC04"], pins=[pin(t, next((k for k, _, _ in CAT if k != "KC04"), None), f"Outside land use, the green book is IDR{n1(ex_land[t] / 1000)} trillion in {t}, {vs(ex_land[t], ex_land[f])} IDR{n1(ex_land[f] / 1000)} trillion in {f}.")],
                                      reading=f"Green lending outside the land use category {moved(ex_land[f], ex_land[t])} from IDR{n1(ex_land[f] / 1000)} trillion in {f} to IDR{n1(ex_land[t] / 1000)} trillion in {t}."),
               "funding": lens(emph=[], pins=[fu and pin(t, None, f"Labelled funding outstanding is IDR{n1(fu / 1000)} trillion in {t}, {pct(fu / green[t] * 100, 0)} of the green book.")],
                               reading=(f"Labelled funding covers {pct(fu / green[t] * 100, 0)} of the green book in {t}." if fu else "")),
               "disclosure": lens(emph=[], pins=[c1 and pin(c1["year"], None, f"{c1['year']}: the twelve printed categories add to {c1['detail'].split('categories ')[1].split(';')[0]}; the printed total is {c1['detail'].split('printed total ')[1].split(';')[0]}."),
                                                  jump and pin(jump[1][0], "KC10", f"Green buildings: IDR{n0(jump[0][1])} billion in {jump[0][0]}, IDR{n0(jump[1][1])} billion in {jump[1][0]}.")],
                                  reading="Marks show where the category table does not add up to its printed total, and a category whose size changes sharply from one year to the next.") if (c1 or jump) else {}})

    # ------------------------------------------------------------------ 4 labelled products
    PR = [("SP03", "Sustainability-linked loans", 1), ("SP01", "Green loans", 2), ("SP06", "Electric vehicle financing", 3), ("SP05", "Green mortgages", 4), ("SP04", "Transition financing", 5), ("SP02", "Social loans", 6)]
    yp = [y for y in yc if sum(1 for k, _, _ in PR if V(k, y) is not None) >= 3]
    if yp:
        tot = {y: sum(V(k, y, "products") or 0 for k, _, _ in PR) for y in yp}; t = yp[-1]
        chart("products", "Loans sold under a sustainability label", "stack", "IDR trillion", yp,
              [{"key": k, "label": lab, "slot": slot, "values": [None if V(k, y) is None else round(V(k, y) / 1000, 2) for y in yp]} for k, lab, slot in PR],
              "Amounts as printed for each labelled product, in IDR trillion. Share of the green book = sum of the products / sum of green categories 1 to " + str(gn) + ".",
              {"lending": lens(emph=[k for k, _, _ in PR], pins=[pin(t, None, f"Labelled products total IDR{n1(tot[t] / 1000)} trillion in {t}, equal to {pct(tot[t] / green[t] * 100, 0)} of the green book.")],
                               reading=f"Products sold under a green, social or sustainability-linked label total IDR{n1(tot[t] / 1000)} trillion in {t}; the green book by category is IDR{n1(green[t] / 1000)} trillion."),
               "sustainability": lens(emph=[k for k, _, _ in PR], pins=[pin(t, None, f"Labelled products equal {pct(tot[t] / green[t] * 100, 0)} of the green book; the rest is lending counted under a category.")],
                                      reading=("Most of the green book is lending classified under an official category, not lending sold as a labelled product." if tot[t] < green[t] / 2 else
                                               f"Labelled products equal {pct(tot[t] / green[t] * 100, 0)} of the green book in {t}."))},
              caveat=(company.get("caveats") or {}).get("products"))

    # ------------------------------------------------------------------ 5 funding
    yf = [y for y in Y if y >= top - 2 and V("FU01", y) and V("FU02", y)]
    if yf:
        t, f = yf[-1], yf[0]
        fu = {y: V("FU01", y, "fundingbook") for y in yf}; sec = {y: V("FU02", y, "fundingbook") for y in yf}; s3 = V("FU03", t, "fundingbook")
        rest = [o for (dp, y), r in rows.items() if dp == "FU01" and y in yf for o in r["others"] if o["kind"] == "restated"]
        chart("fundingbook", "Labelled funding outstanding", "stack", "IDR trillion", yf,
              [{"key": "sec", "label": "Securities issued", "slot": 1, "values": [round(sec[y] / 1000, 2) for y in yf]},
               {"key": "other", "label": "Other labelled funding", "slot": 2, "values": [round((fu[y] - sec[y]) / 1000, 2) for y in yf]}],
              "Nominal value of funding meeting the sustainable activity criteria, as printed in the latest report. Other = total - securities issued. Cover of the green book = total / sum of green categories 1 to " + str(gn) + ".",
              {"funding": lens(emph=["sec", "other"], pins=[t in green and pin(t, None, f"Labelled funding is {pct(fu[t] / green[t] * 100, 0)} of the green book in {t}" + (f" ({pct(fu[f] / green[f] * 100, 0)} in {f})." if f in green and f != t else ".")),
                                                                 s3 and pin(t, "sec", f"Labelled securities are {pct(s3, 2)} of all securities the bank has issued.")],
                               reading=(f"Labelled funding outstanding {rose(fu[f], fu[t])} from IDR{n1(fu[f] / 1000)} trillion in {f} to IDR{n1(fu[t] / 1000)} trillion in {t}." if f != t else
                                        f"Labelled funding outstanding is IDR{n1(fu[t] / 1000)} trillion in {t}.")),
               "lending": lens(emph=["sec", "other"], pins=[t in green and pin(t, None, f"IDR{n1(fu[t] / 1000)} trillion of labelled funding against a green book of IDR{n1(green[t] / 1000)} trillion.")],
                               reading=("Most green lending is funded from the bank's general funding, not from labelled instruments." if t in green and fu[t] < green[t] / 2 else "")),
               "disclosure": lens(emph=[], pins=[rest and pin(yf[0], None, "An earlier report printed this line as the amount raised in the year; the latest report prints the amount outstanding. The two are not comparable.")],
                                  reading="The definition of this line changed between reports.") if rest else {}})

    # ------------------------------------------------------------------ 6 bonds: terms, oversubscription, maturities
    inst = [i for i in ctx["instruments"] if i["identified"]]
    def field(i, name): return next((f["value"] for f in i["fields"] if f["field"] == name and f["value"]), None)
    def year_of(i): return int(i["key"].split("|")[3])
    def num(s):
        m = re.search(r"\d+(?:[.,]\d+)?", s or ""); return float(m.group().replace(",", ".")) if m else None
    bonds = []
    for i in sorted(inst, key=lambda i: (year_of(i), i["name"])):
        if not field(i, "nominal") or not field(i, "issue date"): continue          # an instrument without a printed issue date is not confirmed
        mat = field(i, "maturity") or ""
        bonds.append({"name": i["name"], "year": year_of(i), "nominal": field(i, "nominal"), "issued": field(i, "issue date"),
                      "oversub": num(field(i, "oversubscription")), "maturity": mat, "matYears": sorted({int(y) for y in re.findall(r"20\d\d", mat)}),
                      "refs": sorted({r for f in i["fields"] for r in f["refs"]})[:4]})
        for f in i["fields"]:
            cid = {"oversubscription": "oversub", "maturity": "maturity"}.get(f["field"])
            for r in (f["refs"] if cid and f["value"] else []):
                m = re.match(r"(.+) p\. (\d+)", r)
                if m: used.setdefault(cid, set()).add((m.group(1), int(m.group(2))))
    ov = [b for b in bonds if b["oversub"]]
    if len(ov) >= 2:
        hi, lo = max(ov, key=lambda b: b["oversub"]), min(ov, key=lambda b: b["oversub"])
        chart("oversub", "Demand at issue: orders as a multiple of the amount offered", "hbars", "Times oversubscribed", [f"{b['name']}" for b in ov],
              [{"key": "x", "label": "Oversubscription", "slot": 1, "values": [b["oversub"] for b in ov]}],
              "The oversubscription multiple as printed for each issue, in order of issue year.",
              {"funding": lens(emph=["x"], pins=[pin(hi["name"], "x", f"{hi['name']}: {hi['oversub']:g} times."), pin(lo["name"], "x", f"{lo['name']}: {lo['oversub']:g} times.")],
                               reading=f"Printed oversubscription ranges from {lo['oversub']:g} times ({lo['year']}) to {hi['oversub']:g} times ({hi['year']}).")})
    mb = [b for b in bonds if b["matYears"]]
    if len(mb) >= 2:
        yrs = list(range(min(y for b in mb for y in b["matYears"]), max(y for b in mb for y in b["matYears"]) + 1)); first = yrs[0]
        nfirst = sum(first in b["matYears"] for b in mb)
        chart("maturity", "When the labelled instruments fall due", "ladder", "Year a series matures", yrs,
              [{"key": b["name"], "label": b["name"], "slot": 1, "values": [1 if y in b["matYears"] else None for y in yrs]} for b in mb],
              "Maturity dates as printed for each instrument or series. A dot marks a year in which at least one series matures.",
              {"funding": lens(emph=[b["name"] for b in mb], pins=[pin(first, None, f"{nfirst} of {len(mb)} instruments have a series maturing in {first}.")],
                               reading=f"{nfirst} of the {len(mb)} labelled instruments with a printed maturity have a series falling due in {first}.")})

    # ------------------------------------------------------------------ 7 allocation snapshots per bond
    # allocation categories as the bond reports name them, in English or Indonesian: key, label, colour slot, spellings
    CATN = [("renewable", "Renewable energy", 2, ["renewable", "energiterbarukan", "energibaru"]),
            ("naturalresources", "Natural resources and land use", 1, ["naturalresources", "sustainablenatural", "sumberdayaalam", "penggunaantanah", "penggunaanlahan"]),
            ("cleantransport", "Clean transportation", 4, ["cleantransport", "sustainabletranspor", "greentranspor", "environmentallyfriendlytranspor", "transportasiramahlingkungan", "transportasibersih"]),
            ("water", "Water and wastewater", 6, ["water", "airlimbah", "pengelolaanair"]),
            ("greenbuilding", "Green buildings", 5, ["greenbuilding", "gedungberwawasan", "bangunanberwawasan", "bangunanhijau"]),
            ("waste", "Waste to energy and waste management", 8, ["wastetoenergy", "wastemanagement", "pengolahansampah", "manajemenlimbah"]),
            ("cities", "Sustainable cities and communities", 3, ["cities", "kotadanpermukiman", "kotaberkelanjutan"]), ("health", "Healthcare", 5, ["health", "kesehatan"]),
            ("decentwork", "Decent work and economic growth", 7, ["decentwork", "pekerjaanlayak"]), ("gender", "Gender equality", 8, ["gender"])]
    sq = lambda s: re.sub(r"[^a-z]", "", (s or "").lower())
    def catkey(c): return next(((k, lab, slot) for k, lab, slot, names in CATN if any(n in sq(c) for n in names)), (sq(c)[:16], c, 7))
    by = {}
    for s in snaps:
        if date_key(s["as_of"]): by.setdefault(s["key"], []).append(s)
    for key, ss in by.items():
        rep = lambda s: min((m.group(1) for r in s["refs"] for m in [re.match(r"(\w+ \d{4})", r)] if m), default="")
        ss = sorted(ss, key=lambda s: (date_key(s["as_of"]), rep(s)))
        if len(ss) < 2: continue
        cid = "alloc-" + re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-")
        full = [s["as_of"] for s in ss]; shares = []; keys = {}
        labels = [(lambda k: f"{list(MONTHS)[k[1] - 1][:3].capitalize()} {k[0]}")(date_key(s["as_of"])) for s in ss]      # short axis labels; the full dates are in the text
        dup = {l for l in labels if labels.count(l) > 1}
        labels = [f"{l} ({rep(s)})" if l in dup else l for l, s in zip(labels, ss)]          # two reports printing the same date: keep both, named by report
        tots = [s["total"] if s["total"] is not None else sum(l["amount"] for l in s["lines"]) for s in ss]
        bn = lambda v, s: f"IDR{v:,.0f} billion" if "billion" in (s["unit"] or "").lower() else f"{v:,.0f}"
        same = [(a["as_of"], f"{a['refs'][0]} prints {bn(ta, a)} and {b['refs'][0]} prints {bn(tb, b)}")
                for i, (a, ta) in enumerate(zip(ss, tots)) for b, tb in list(zip(ss, tots))[i + 1:] if a["as_of"] == b["as_of"] and abs(ta - tb) > 0.5]
        acap = (f"Two reports give the same date, {same[0][0]}, with different amounts: " + "; ".join(t for _, t in same) + ". Both are shown as printed.") if same else None
        for s in ss:
            tot = sum(l["amount"] for l in s["lines"]); d = {}
            for l in s["lines"]:
                k, lab, slot = catkey(l["category"]); keys[k] = (lab, slot); d[k] = d.get(k, 0) + l["amount"] / tot * 100
            shares.append(d)
            for r in s["refs"]:
                m = re.match(r"(.+) p\. (\d+)", r)
                if m: used.setdefault(cid, set()).add((m.group(1), int(m.group(2))))
        order = sorted(keys, key=lambda k: keys[k][1])
        drift = sum(abs(shares[-1].get(k, 0) - shares[0].get(k, 0)) for k in keys) / 2
        chg = lambda k: shares[-1].get(k, 0) - shares[0].get(k, 0)
        big = max(keys, key=lambda k: (round(abs(chg(k)), 1), chg(k)))          # the largest shift; on a tie, the category that grew
        gone = [keys[k][0] for k in keys if shares[0].get(k, 0) > 0 and shares[-1].get(k, 0) == 0]
        name = ss[0]["name"]
        chart(cid, f"{name}: where the proceeds are allocated", "share", "% of proceeds", labels,
              [{"key": k, "label": keys[k][0], "slot": keys[k][1], "values": [round(d.get(k, 0), 1) for d in shares]} for k in order],
              "Each allocation report's amounts by category, divided by that report's total. Movement between the first and last snapshot = half the sum of the absolute changes in category shares.",
              {"funding": lens(emph=order, pins=[pin(labels[-1], None, f"Between {full[0]} and {full[-1]}, {pct(drift, 0)} of the allocation moved to different categories.")],
                               reading=(f"The proceeds were reported as fully allocated at every date; the categories they are allocated to changed by {pct(drift, 0)} between {full[0]} and {full[-1]}."
                                        if max(tots) - min(tots) <= 0.5 else
                                        f"The amount allocated rose from {bn(tots[0], ss[0])} at {full[0]} to {bn(tots[-1], ss[-1])} at {full[-1]}; each share is of the amount allocated at that date. "
                                        f"The categories changed by {pct(drift, 0)} over the same period.")),
               "sustainability": lens(emph=[big] + [k for k in keys if keys[k][0] in gone],
                                      pins=[pin(labels[-1], big, f"{keys[big][0]}: {pct(shares[0].get(big, 0), 0)} of proceeds at {full[0]}, {pct(shares[-1].get(big, 0), 0)} at {full[-1]}."),
                                            gone and pin(labels[0], next(k for k in keys if keys[k][0] == gone[0]), f"{', '.join(gone)}: in the first snapshot, not in the last.")],
                                      reading=f"The largest shift is in {keys[big][0].lower()}, from {pct(shares[0].get(big, 0), 0)} to {pct(shares[-1].get(big, 0), 0)} of proceeds.")},
              caveat=acap, extra={"bond": name})

    # ------------------------------------------------------------------ 8 financed emissions
    ye = [y for y in Y if V("FE04", y) is not None and V("FE05", y) is not None and V("FE06", y) is not None]
    if len(ye) >= 2:
        t, f = ye[-1], ye[0]
        SE = [("FE04", "Coal", 1), ("FE05", "Oil and gas", 2), ("FE06", "Power generation", 3)]
        v = {k: {y: V(k, y, "emissions") for y in ye} for k, _, _ in SE}; cov = {y: V("FE03", y, "emissions") for y in ye}; tot = {y: V("FE01", y, "emissions") for y in ye}
        rs = [(dp, y, o) for (dp, y), r in rows.items() if dp in ("FE04", "FE05", "FE06") and r["primary"] for o in r["others"] if o["kind"] == "restated"]
        chart("emissions", "Financed emissions in three fossil-linked sectors", "bars", "Million tCO2e", ye,
              [{"key": k, "label": lab, "slot": slot, "values": [v[k][y] for y in ye]} for k, lab, slot in SE],
              "Absolute financed emissions attributed to each sector, as printed. Each report year uses financing data from the December before.",
              {"sustainability": lens(emph=["FE04", "FE05", "FE06"], pins=[pin(t, "FE04", f"Coal: {n2(v['FE04'][t])} million tCO2e in {t}, {n2(v['FE04'][f])} in {f}."),
                                                                             cov[t] and cov[f] and pin(t, None, f"The share of the loan book measured rose from {pct(cov[f])} to {pct(cov[t])}, so part of any rise is wider measurement." if cov[t] > cov[f] else
                                                                                                      f"The share of the loan book measured was {pct(cov[f])} in {f} and {pct(cov[t])} in {t}.")],
                                      reading=(f"Total financed emissions are {n1(tot[t])} million tCO2e in {t} ({n1(tot[f])} in {f}), measured on {pct(cov[t])} of the loan book ({pct(cov[f])} in {f})." if tot[t] and tot[f] and cov[t] and cov[f] else "")),
               "lending": lens(emph=["FE05"], pins=[pin(t, "FE05", f"Oil and gas: {n2(v['FE05'][t])} million tCO2e in {t}, {n2(v['FE05'][f])} in {f}.")],
                               reading=("" if located("PO03") else "The bank prints no rupiah exposure for these sectors in the documents read; financed emissions are the only sector figures available.")),
               "disclosure": lens(emph=[], pins=[pin(y, dp, f"{dmap[dp]['name'].split(': ')[-1].capitalize()} for {y}: {o['raw']} in the earlier report, {P(dp, y)['raw']} in the latest.") for dp, y, o in rs[:3]],
                                  reading="Marks show figures that a later report printed differently from the report before it.") if rs else {}})
        iy = [y for y in ye if V("FE02", y) is not None]
        if len(iy) >= 2:
            chart("intensity", "Financed emissions per rupiah financed", "line", "tCO2e per IDR billion", iy,
                  [{"key": "int", "label": "Emissions intensity", "slot": 1, "values": [V("FE02", y, "intensity") for y in iy]}],
                  "Financed emissions intensity as printed.",
                  {"sustainability": lens(emph=["int"], pins=[pin(iy[-1], "int", f"{n2(V('FE02', iy[-1]))} in {iy[-1]}, {n2(V('FE02', iy[0]))} in {iy[0]}.")],
                                          reading=(f"Intensity fell from {n2(V('FE02', iy[0]))} to {n2(V('FE02', iy[-1]))} tCO2e per IDR billion while absolute financed emissions rose."
                                                   if V('FE02', iy[-1]) < V('FE02', iy[0]) and tot[t] and tot[f] and tot[t] > tot[f] else
                                                   f"Intensity {rose(V('FE02', iy[0]), V('FE02', iy[-1]))} from {n2(V('FE02', iy[0]))} to {n2(V('FE02', iy[-1]))} tCO2e per IDR billion."))})

    # ------------------------------------------------------------------ 9 certified customers
    yk = [y for y in Y if V("SF08", y) is not None and not flagged("SF08", y)]
    if len(yk) >= 2:
        chart("customers", "Palm oil customers holding ISPO or RSPO certification", "bars", "Customers", yk,
              [{"key": "n", "label": "Certified customers", "slot": 1, "values": [V("SF08", y, "customers") for y in yk]}],
              "The number of certified debtors as printed, corporate and commercial segments together.",
              {"sustainability": lens(emph=["n"], pins=[pin(yk[-1], "n", f"{n0(V('SF08', yk[-1]))} certified customers in {yk[-1]}, {n0(V('SF08', yk[0]))} in {yk[0]}.")],
                                      reading=f"The number of certified palm oil customers went from {n0(V('SF08', yk[0]))} in {yk[0]} to {n0(V('SF08', yk[-1]))} in {yk[-1]}.")})

    # ------------------------------------------------------------------ 10 financial context: small multiples, one measure per panel
    FM = [("SF03", "Sustainable share of loans", "%"), ("FN04", "Gross bad-loan ratio", "%"), ("FN05", "Net interest margin", "%"), ("FN06", "Return on assets", "%")]
    yfm = [y for y in Y if sum(V(k, y) is not None for k, _, _ in FM) >= 2]
    full = [y for y in yfm if all(V(k, y) is not None for k, _, _ in FM)]
    if len(full) >= 3:
        rev = [(y, V("SP07", y, "financials")) for y in Y if V("SP07", y) is not None]; npl = V("SP08", top, "financials")
        chart("financials", "The sustainable share beside the bank's ratios", "multi", "%", yfm,
              [{"key": k, "label": lab, "slot": 1, "values": [V(k, y, "financials") for y in yfm]} for k, lab, _ in FM],
              "Each panel is one printed ratio on its own scale. Ratios are bank only. No relationship between the panels is estimated: " + NUM[len(yfm)].lower() + " yearly points for one bank cannot support one.",
              {"lending": lens(emph=[k for k, _, _ in FM], pins=[],
                               reading=f"From {full[0]} to {full[-1]}: sustainable share {pct(V('SF03', full[0]))} to {pct(V('SF03', full[-1]))}; bad-loan ratio {pct(V('FN04', full[0]), 2)} to {pct(V('FN04', full[-1]), 2)}; "
                                       f"net interest margin {pct(V('FN05', full[0]), 2)} to {pct(V('FN05', full[-1]), 2)}; return on assets {pct(V('FN06', full[0]), 2)} to {pct(V('FN06', full[-1]), 2)}.")},
              extra={"stats": [s for s in [rev and {"label": f"Revenue from sustainable products, {rev[-1][0]}", "value": pct(rev[-1][1]), "note": "of total revenue, as the bank reports it"},
                                           npl is not None and {"label": f"Bad-loan ratio the bank reports for its sustainable products, {top}", "value": pct(npl, 2), "note": "the report does not say which portfolio this covers"},
                                           V("SF02", top) and V("SF01", top) and {"label": f"Sustainable financing against the bank's target, {top}", "value": pct(V("SF01", top, "financials") / V("SF02", top, "financials") * 100, 0),
                                                                                    "note": f"IDR{n1(V('SF01', top) / 1000)} trillion against a target of IDR{n1(V('SF02', top) / 1000)} trillion"}] if s]})

    # ------------------------------------------------------------------ 11 policy statements
    pol = []
    for b in result["blocks"]:
        for r in b["rows"]:
            if r["id"] in ("PO01", "PO02", "PO04", "PO05", "PO06", "PO03"):
                st = r.get("statement")
                ok = st and st["state"] == "ok"
                pol.append({"id": r["id"], "name": r["name"], "answer": st["answer"] if ok else "Not located in the documents read" if not st else "Read once only; held until confirmed",
                            "quote": st.get("quote") if ok else None, "ref": st.get("ref") if ok else None})
                if ok:
                    m = re.match(r"(.+) p\. (\d+)", st["ref"]);
                    if m: used.setdefault("policy", set()).add((m.group(1), int(m.group(2))))
    if pol:
        chart("policy", "What the bank states about fossil lending and targets", "table", "", [], [],
              "Each answer is taken from a sentence in the report, quoted beside it. 'Not located' means the documents read do not print it; it is not a finding that the bank has no such policy or figure.",
              {"sustainability": lens(emph=[], pins=[], reading="Statements are shown as printed, beside the figures they relate to in the charts above."),
               "disclosure": lens(emph=[], pins=[], reading="Items marked 'Not located' are datapoints the documents read do not print.")},
              extra={"rows": pol})

    # ------------------------------------------------------------------ 12 disclosure checks
    HOLD = ("FE01", "SF07", "SF09", "FN08")
    def pl(n, one, many): return f"{n} {one if n == 1 else many}"
    def unlink(d): return re.sub(r"^[A-Z]{2}\d{2}: ", "", d)
    def subject(c): return dmap[c["cells"][0]]["name"] if c.get("cells") and c["cells"][0] in dmap else ""
    arith = [{"name": c["name"], "year": c["year"], "result": "Does not tie" if c["ok"] is False else "Ties", "detail": c["detail"]} for c in checks if c["id"] in ("C1", "C2") and c["ok"] is not None]
    conf = [{"name": subject(c), "year": c["year"], "detail": unlink(c["detail"])} for c in checks if c["id"] == "C3" and c["cells"][0] not in HOLD]
    rest = [{"name": subject(c), "year": c["year"], "detail": unlink(c["detail"])} for c in checks if c["id"] == "C4" and c["cells"][0] not in HOLD]
    alloc_ok = [c for c in checks if c["id"] == "C5"]
    for c in checks:
        for m in re.finditer(r"\(((?:SR|FS|GBR|SBR)[^()]*?) p\. (\d+)", c["detail"]): used.setdefault("checks", set()).add((m.group(1), int(m.group(2))))
    chart("checks", "Where the reports agree and disagree with themselves", "checks", "", [], [],
          "Arithmetic checks compare printed components with printed totals, allowing for the precision each figure is printed to. A figure 'printed two ways' appears with different values in one report. 'Restated' means a later report prints a different figure for the same year in a table.",
          {"disclosure": lens(emph=[], pins=[], reading=f"{sum(a['result'] == 'Does not tie' for a in arith)} of {len(arith)} arithmetic checks do not tie; {pl(len(conf), 'figure is', 'figures are')} printed two ways; {pl(len(rest), 'figure was', 'figures were')} restated between reports; "
                                                        f"{sum(c['ok'] for c in alloc_ok)} of {len(alloc_ok)} bond allocation checks tie." if alloc_ok else
                                                f"{sum(a['result'] == 'Does not tie' for a in arith)} of {len(arith)} arithmetic checks do not tie; {pl(len(conf), 'figure is', 'figures are')} printed two ways; {pl(len(rest), 'figure was', 'figures were')} restated between reports.")},
          extra={"arith": arith, "conflicts": conf, "restated": rest,
                 "notes": [{"text": n["text"], "ref": n["ref"], "url": (DOC_URL[n["doc"]][1] + f"#page={n['page']}") if DOC_URL.get(n.get("doc"), (None, None))[1] else None} for n in company.get("notes") or []]})

    held = list(company.get("heldBack") or [])

    # ------------------------------------------------------------------ headline indicators
    H = []
    t = top
    if V("SF03", t): 
        pk = max((y for y in Y if V("SF03", y)), key=lambda y: V("SF03", y))
        H.append({"label": "Sustainable share of loans", "value": pct(V("SF03", t)), "note": f"{t} · {pct(V('SF03', pk))} in {pk}" if pk != t else f"{t}", "lens": "lending"})
    if t in ex_land and t in L:
        f = min(y for y in ex_land if y in L); H.append({"label": "Green outside land use", "value": pct(ex_land[t] / L[t] * 100), "note": f"of loans, {t} · {pct(ex_land[f] / L[f] * 100)} in {f}" if f != t else f"of loans, {t}", "lens": "sustainability"})
    if t in green and big_c:
        f = min(green); H.append({"label": "Largest green category", "value": pct(V(big_c, t) / green[t] * 100, 0),
                                  "note": f"{CATS[big_c][2]}, {t} · {pct((V(big_c, f) or 0) / green[f] * 100, 0)} in {f}" if f != t else f"{CATS[big_c][2]}, {t}", "lens": "lending"})
    if V("FU01", t) and t in green: H.append({"label": "Green book covered by labelled funding", "value": pct(V("FU01", t) / green[t] * 100, 0), "note": f"{t}", "lens": "funding"})
    if V("FE04", t) is not None:
        f = min(y for y in Y if V("FE04", y) is not None); H.append({"label": "Coal financed emissions", "value": f"{n2(V('FE04', t))} Mt", "note": f"{t} · {n2(V('FE04', f))} Mt in {f}" if f != t else f"{t}", "lens": "sustainability"})
    if arith: H.append({"label": "Arithmetic checks that do not tie", "value": f"{sum(a['result'] == 'Does not tie' for a in arith)} of {len(arith)}", "note": f"{pl(len(conf), 'figure', 'figures')} printed two ways", "lens": "disclosure"})

    # ------------------------------------------------------------------ lending by borrower: third-party estimates, not read from the bank's reports
    ext_path = pathlib.Path(__file__).resolve().parent.parent / "lib" / "gpf" / "external.json"
    if ext_path.exists() and json.loads(ext_path.read_text()).get("bank") == company["name"]:
        e = json.loads(ext_path.read_text()); tp = e["top"]; tot = e["lending"]; span = f"{e['from']} to {e['to']}"
        third = {"badge": "Third-party estimate", "sources": [{"label": "Third-party source", "url": None}]}
        note = ("Estimates from a third-party source, not figures printed by the bank and not read by SANARA from its reports. Amounts are new loans and credit facilities "
                "added up over the period, not balances outstanding. Where the split of a deal between banks was not public, the bank's part was estimated.")
        three = sum(g["amount"] for g in tp[:3])
        chart("borrowers", f"Forest-risk commodity lending by borrower group, {span}", "hbars", "USD million", [g["name"] for g in tp],
              [{"key": "x", "label": "Loans and credit facilities", "slot": 1, "values": [g["amount"] for g in tp]}],
              f"Loans and revolving credit facilities to company groups in palm oil, pulp and paper, rubber and timber, summed by group for {span}. Bond and share underwriting is left out. The ten largest of {e['groups']} groups are shown.",
              {"lending": lens(emph=["x"], pins=[pin(tp[0]["name"], "x", f"{tp[0]['name']}: USD{tp[0]['amount']:,.0f} million, {pct(100 * tp[0]['amount'] / tot, 0)} of the total."),
                                                 pin(tp[2]["name"], "x", f"The three largest groups account for {pct(100 * three / tot, 0)} of USD{tot:,.0f} million.")],
                               reading=f"A third-party estimate puts lending to {e['groups']} forest-risk commodity groups at USD{tot:,.0f} million over {span}.")}, caveat=note, extra=third)
        yy = e["years"]; SEC = [("Palm oil", 1), ("Pulp & paper", 2), ("Other", 3)]
        peak = max(yy, key=lambda r: sum(r[k] for k, _ in SEC))
        chart("borrowers-year", "Forest-risk commodity lending by year and sector", "stack", "USD million", [r["year"] for r in yy],
              [{"key": k, "label": k if k != "Other" else "Rubber, timber and other", "slot": sl, "values": [r[k] or None for r in yy]} for k, sl in SEC],
              f"The same loans and credit facilities by the year the facility was arranged and the commodity the borrower's business is attributed to. {e['to']} is a part year and is left out.",
              {"lending": lens(emph=[k for k, _ in SEC], pins=[pin(peak["year"], None, f"{peak['year']}: USD{sum(peak[k] for k, _ in SEC):,.0f} million, the largest year.")],
                               reading=f"Pulp and paper and palm oil carry almost all of the estimate; the largest year is {peak['year']}.")}, caveat=note, extra=third)

    order = {"lending": ["growth", "share", "composition", "products", "financials", "fundingbook", "emissions", "borrowers", "borrowers-year"],
             "funding": ["fundingbook", "oversub", "maturity"] + [c["id"] for c in charts if c["id"].startswith("alloc-")] + ["composition"],
             "sustainability": ["share", "composition", "products", "customers", "emissions", "intensity"] + [c["id"] for c in charts if c["id"].startswith("alloc-")] + ["policy"],
             "disclosure": ["checks", "composition", "growth", "fundingbook", "emissions", "policy"]}
    have = {c["id"]: c for c in charts}
    have_rows = lambda x: False
    said = lambda x: bool(x and (x.get("reading") or x.get("pins") or have_rows(x)))
    order = {l: [i for i in ids if i in have and (said(have[i]["lenses"].get(l)) or (have[i]["kind"] in ("table", "checks") and l in have[i]["lenses"]))] for l, ids in order.items()}
    return {"company": {"ticker": company["ticker"], "name": company["name"], "industry": company.get("industry", "")}, "years": [min((y for (dp, y), r in rows.items() if r["primary"] and y >= Y[0]), default=top), top], "updated": (lambda d: f"{int(d[8:10])} {list(MONTHS)[int(d[5:7]) - 1].capitalize()} {d[:4]}")(result["run"]["combined"]), "definitions": result["run"]["definitions"],
            "lenses": [{"key": k, "name": n, "question": q, "charts": order[k]} for k, n, q in LENSES], "headline": H, "charts": charts, "bonds": bonds, "heldBack": held,
            "documents": [{"label": DOC_URL.get(r["label"], (r["label"],))[0], "url": DOC_URL.get(r["label"], (None, None))[1], "pages": r["pagesRead"]} for r in result["runs"]]}
