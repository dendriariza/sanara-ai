"""Green Project Financing pilot pipeline. Separate from the Workers pipeline (triage.py / extract.py / finalize.py):
it reads whole tables with every year column, keeps bonds as records with dated allocation snapshots, and writes to
its own tables (gpf_*) and its own results file. Nothing here touches indicators, extractions or observations.

What it borrows from the first pipeline, because those problems were already solved there:
  - language filter and table view of a page (pagetext.clean_document, layout.layout_text)
  - number parsing for mixed decimal commas and points (common.parse_number)
  - "the figure must be on the page" and "the quote must be on the page" gates (common.number_in_quote, quote_lines_on_page)
  - year by column position as a check on the model's column (layout.year_of_value)
  - a second, independent reading from the page image (same rendering as extract.page_renderer)

Steps
  1 locate   pages are chosen in code from the search keywords in the definitions; no model call
  2 read     each page is read twice by the model (text with table view, then the page image); it returns tables in full
             (every row, every year column), figures outside tables, policy statements and bond facts
  3 map      rows are tagged with a datapoint ID by the model in both readings; a cell counts only where the readings agree
  4 choose   per datapoint and year, one primary value; every other printed value is kept and listed
  5 check    arithmetic and consistency checks in code
  6 score    comparison with the hand-read figures (answer key) from the definitions workbook

  python3 -I pipeline/gpf_run.py --doc reports/BMRI_SR_2025.pdf --ticker BMRI --fy 2025 --budget 5
  options: --pages 406,407 (only these)  --max-pages 45  --locate-only  --replay FILE (stored model output, for tests)
"""
import argparse, base64, datetime, json, os, re, sys, threading, uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))
from common import parse_number, number_in_quote, quote_lines_on_page  # noqa: E402
from pagetext import clean_document  # noqa: E402
from layout import year_of_value  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEFS = ROOT / "taxonomy/green-financing/definitions.json"
OUT = ROOT / "lib/gpf/run.json"
RUNS = ROOT / "taxonomy/green-financing/runs"
PROMPT_VERSION = "g1.0"
WORKERS = int(os.environ.get("EXTRACT_WORKERS") or 6)

# ------------------------------------------------------------------------------------------------ 1 locate
GENERIC = {"target", "persentase", "%", "x", "coverage", "revenue", "pendapatan", "investasi", "realisasi", "2030", "2060", "kpi", "nim", "roa",
           "framework", "certified", "in progress", "dalam proses", "contribution", "classification", "loans", "mining", "coal", "total kredit"}
BOND_WORDS = ["green bond", "sustainability bond", "social bond", "esg repo", "obligasi hijau", "obligasi berwawasan", "use of proceeds",
              "allocation report", "impact report", "oversubscri", "coupon", "second party opinion", "eligible category", "sustainability-linked",
              "allocation of proceeds", "refinanced", "allocation proportion", "green category", "social category", "impact indicators", "external review"]
FOSSIL = ["coal", "batu bara", "batubara", "oil and gas", "minyak dan gas", "fossil"]
POLICY_WORDS = ["not providing financing", "does not finance", "no financing", "tidak membiayai", "exclusion", "phase-out", "phase out", "new mining",
                "coal-fired", "pltu", "sector polic", "sector-specific", "amdal", "net zero", "interim target"]


def _low(s): return re.sub(r"\s+", " ", (s or "").lower())


def locate(pages, defs, max_pages):
    """-> list of {page, score, datapoints, bond, policy, table} sorted by score. A page is chosen when several datapoints' keywords are
    on it (fewer when it is a table page), when it carries bond vocabulary, or when it states a fossil-sector lending policy.
    The page after a bond page is taken too when it continues the subject: allocation and impact tables run over several pages."""
    kws = {d["id"]: [k.lower() for k in d["keywords"] if len(k) >= 4 and k.lower() not in GENERIC] for d in defs}
    # a keyword found on a large share of the report's pages ("msme", "sustainable financing") says little about any one page
    texts = {p["page"]: _low(p["clean"] or p["raw"]) for p in pages}
    allk = {k for ks in kws.values() for k in ks}
    common = {k for k in allk if sum(k in t for t in texts.values()) > max(12, 0.05 * len(pages))}
    kws = {i: [k for k in ks if k not in common] for i, ks in kws.items()}
    info = {}
    for p in pages:
        t = texts[p["page"]]
        if len(t) < 200 and not p["layout"]: continue
        if len(re.findall(r"\.{8,}\s*\d{1,3}", p["raw"] or "")) >= 6: continue                 # contents pages
        hit = {i: sum(k in t for k in ks) for i, ks in kws.items()}
        dps = sorted(i for i, n in hit.items() if n)
        bond = sum(w in t for w in BOND_WORDS)
        policy = sum(w in t for w in POLICY_WORDS) if any(w in t for w in FOSSIL) else 0
        score = len(dps) + sum(min(n, 3) for n in hit.values()) * 0.5 + (3 if p["layout"] else 0) + bond * 1.5 + (6 if policy >= 2 else 0)
        take = len(dps) >= 5 or (p["layout"] and len(dps) >= 3) or bond >= 3 or (p["layout"] and bond >= 2) or policy >= 2
        info[p["page"]] = {"page": p["page"], "score": round(score, 1), "datapoints": dps, "bond": bond, "policy": policy, "table": bool(p["layout"]), "take": take}
    for n in sorted(info):
        prev = info.get(n - 1)
        if not info[n]["take"] and prev and prev["take"] and prev["bond"] >= 2 and (info[n]["bond"] >= 1 or info[n]["table"]):
            info[n]["take"] = True; info[n]["score"] = max(info[n]["score"], prev["score"] - 1)
    out = sorted((x for x in info.values() if x["take"]), key=lambda x: -x["score"])
    return out[:max_pages]


# ------------------------------------------------------------------------------------------------ 2 read
KINDS = ["green_bond", "social_bond", "sustainability_bond", "sustainability_linked", "repo", "loan_facility", "other"]
_INST = {"kind": {"type": "string", "enum": KINDS}, "phase": {"type": "string"}, "currency": {"type": "string"}, "year_issued": {"type": "integer"}}
_S = {"type": "string"}
SCHEMA = {"type": "object", "properties": {
    "tables": {"type": "array", "items": {"type": "object", "properties": {
        "title": _S, "columns": {"type": "array", "items": _S},
        "rows": {"type": "array", "items": {"type": "object", "properties": {
            "label": _S, "unit": _S, "datapoint_id": {"type": ["string", "null"]}, "cells": {"type": "array", "items": _S}},
            "required": ["label", "cells"]}}}, "required": ["columns", "rows"]}},
    "figures": {"type": "array", "items": {"type": "object", "properties": {
        "datapoint_id": _S, "year": {"type": "integer"}, "value": _S, "unit": _S, "quote": _S}, "required": ["datapoint_id", "year", "value", "quote"]}},
    "statements": {"type": "array", "items": {"type": "object", "properties": {
        "datapoint_id": _S, "answer": _S, "quote": _S}, "required": ["datapoint_id", "answer", "quote"]}},
    "instruments": {"type": "array", "items": {"type": "object", "properties": {
        **_INST, "name": _S, "nominal": _S, "issue_date": _S, "maturity": _S, "series_tenor_coupon": _S, "oversubscription": _S, "framework": _S,
        "minimum_allocation": _S, "second_party_opinion": _S, "external_review": _S}, "required": ["kind", "name"]}},
    "allocations": {"type": "array", "items": {"type": "object", "properties": {
        **_INST, "as_of": _S, "unit": _S, "total": _S,
        "lines": {"type": "array", "items": {"type": "object", "properties": {"category": _S, "basis": _S, "amount": _S, "share": _S}, "required": ["category", "amount"]}}},
        "required": ["kind", "lines"]}},
    "impacts": {"type": "array", "items": {"type": "object", "properties": {
        **_INST, "project": _S, "indicator": _S, "value": _S, "unit": _S}, "required": ["kind", "indicator", "value"]}},
}, "required": ["tables", "figures", "statements", "instruments", "allocations", "impacts"]}

SYSTEM = """You read ONE page of an Indonesian bank's annual or sustainability report for a dataset on green and sustainable financing.
You are a transcriber, not an analyst. Everything you return must be printed on the page you are given.

Return six lists. Leave a list empty when the page has nothing for it.

1. tables. For every table on the page that contains at least one row matching a datapoint in the CATALOGUE below, transcribe the WHOLE
   table: every row, in order, and every period column.
   - columns: the header of each value column exactly as printed, left to right, e.g. ["2025", "2024", "2023"]. Do not include the label,
     unit or reference columns. If a column is a target and not an actual figure, write it as "target 2025".
   - rows[].cells: one string per column, exactly as printed, keeping the separators (write "24,30" if the page prints 24,30, and
     "315,841" if it prints 315,841). A dash stays "-". "N/A" stays "N/A". An empty cell is "".
   - rows[].label: the row label as printed. When a label is split over lines, join it. When a row belongs to a group (for example
     "Certified" under "Total"), write the group first: "Total - Certified".
   - rows[].unit: the unit printed for the row or for the table, exactly as printed, even if it looks wrong.
   - rows[].datapoint_id: the catalogue ID when the row is that datapoint as defined, otherwise null. Breakdowns, sub-rows, segment rows
     and rows that only resemble a datapoint are null. When a target and a realisation are printed as two rows, they are two rows.
   Skip tables with no catalogue datapoint in them.

2. figures. Catalogue figures printed OUTSIDE tables: headline numbers, infographics, charts, sentences. One entry per figure and year:
   the datapoint ID, the year the figure refers to, the value as printed with its separators, the unit as printed (for example
   "IDR trillion"), and a quote copied word for word from the page that contains the value (at most 200 characters).
   Give a year only when the page makes it clear; a sentence beginning "In 2025" or a current-year headline in a report for the
   REPORT YEAR counts. Do not repeat figures you already gave in a table.

3. statements. For catalogue datapoints whose answer is Y/N, a category or text: the answer in the form the catalogue asks for, and the
   sentence that supports it, copied word for word. Answer "Y" only when the page says it in so many words. Never answer "N" from
   silence: if the page does not address the datapoint, leave it out.

4. instruments. Facts about a labelled funding instrument that THIS company issued or borrowed (green bond, sustainability bond, social
   bond, ESG repo, sustainability-linked loan facility). Not instruments it bought, arranged or underwrote for others.
   Identify each by kind, phase ("1", "2", or "" when none), currency ("IDR", "USD") and year issued. Fill only the fields printed on
   this page, as printed; leave the others as "".

5. allocations. A use-of-proceeds table for such an instrument: the as-of date as printed, the unit, each line (category, whether
   financed or refinanced and the loan years as printed, amount as printed, share as printed), and the printed total.

6. impacts. Impact figures reported for such an instrument: project as labelled, indicator, value as printed, unit.

Rules for all six
- Never calculate, convert, round or correct. Never fill a gap from another page or from what you know about the company.
- Copy digits exactly. If you cannot read a figure with certainty, leave that cell "" rather than guess.
- A datapoint may be printed on a page more than once with different values. Return every occurrence; do not choose between them.
"""
IMAGE_FRAME = """You are given an IMAGE of the page instead of its text. Read every label and figure from the image itself, as an independent
second reading. Take particular care with which column each figure sits in and with merged or stacked row labels."""


def catalogue(defs):
    lines = ["CATALOGUE (ID | name | answer | definition | how it is recorded)"]
    for d in defs:
        ans = d["unit"] if d["type"] == "Number" else f"{d['type']}: {d['allowed']}"
        lines.append(f"{d['id']} | {d['name']} | {ans} | {d['definition']} | {d['rule']}")
    return "\n".join(lines)


def read_page(job):
    """Both readings of one page. Runs in a worker thread; no shared state."""
    page, clean, layout, ticker, fy, system, render, replay = job
    if replay is not None:
        return page, [(1, replay.get(f"{page}:1") or EMPTY, {}, "text"), (2, replay.get(f"{page}:2") or EMPTY, {}, "image")]
    from llm import structured_call, MODEL_EXTRACT
    head = f"COMPANY TICKER: {ticker}\nREPORT YEAR: {fy}\n\n"
    view = f"\n\nTABLE VIEW OF THE SAME PAGE (words kept in their printed positions):\n<<<\n{layout[:20000]}\n>>>" if layout else ""
    out = []
    res, usage = structured_call(MODEL_EXTRACT, system, "", head + f"PAGE {page}:\n<<<\n{clean[:16000]}\n>>>{view}", "page_reading", SCHEMA, max_tokens=8000)
    out.append((1, res, usage, "text"))
    img = None
    try: img = render(page)
    except Exception as e: print(f"  page {page}: image not rendered ({type(e).__name__}: {e})", file=sys.stderr, flush=True)
    if img:
        content = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(img).decode()}},
                   {"type": "text", "text": head + f"The image above is PAGE {page}."}]
        res, usage = structured_call(MODEL_EXTRACT, system, IMAGE_FRAME, content, "page_reading", SCHEMA, max_tokens=8000)
        out.append((2, res, usage, "image"))
    return page, out


EMPTY = {"tables": [], "figures": [], "statements": [], "instruments": [], "allocations": [], "impacts": []}

# ------------------------------------------------------------------------------------------------ 3 map and compare
DASH = re.compile(r"^\s*[-–—]\s*$")
SCALE = {"trillion": 1e3, "triliun": 1e3, "billion": 1.0, "miliar": 1.0, "milyar": 1.0, "million": 1e-3, "juta": 1e-3}   # to IDR billion


def col_year(header):
    m = re.search(r"(20\d\d)", header or "")
    return (int(m.group(1)) if m else None), bool(re.search(r"target", header or "", re.I))


def to_unit(value, printed_unit, want_unit):
    """Value in the datapoint's unit when both are rupiah amounts with a scale word; otherwise the value as printed."""
    if value is None: return None
    pu, wu = _low(printed_unit), _low(want_unit)
    ps = next((f for w, f in SCALE.items() if w in pu), None); ws = next((f for w, f in SCALE.items() if w in wu), None)
    if ps is None or ws is None or ("usd" in pu) != ("usd" in wu): return value
    return value * ps / ws


_NUMTOK = re.compile(r"\d[\d.,]*\d|\d")


def num_token(raw):
    """The figure inside a printed string: 'IDR166.2 trillion' -> '166.2'."""
    m = _NUMTOK.search(raw or "")
    return m.group(0) if m else ""


def decimals(raw):
    """Decimal places as printed. A group of exactly three digits after the last separator is a thousands group, not decimals."""
    m = re.search(r"[.,](\d+)$", num_token(raw))
    return len(m.group(1)) if m and len(m.group(1)) != 3 else 0


def first_number(raw):
    """'93 (eq. 1,540)' -> 93.0; '56%' -> 56.0."""
    return parse_number(num_token(raw or ""))


def shown(raw, unit):
    """A figure with its unit for display, without repeating a unit that is already inside the printed string."""
    return raw if re.search(r"[A-Za-z%]", raw or "") or not unit else f"{raw} {unit}"


def flatten(page, res, dmap, fy):
    """One reading of a page -> lists of plain records."""
    cells, stmts, inst, alloc, imp, unmapped = [], [], [], [], [], []
    for t in res.get("tables") or []:
        cols = [col_year(c) for c in (t.get("columns") or [])]
        for r in t.get("rows") or []:
            dp = r.get("datapoint_id"); label = (r.get("label") or "").strip()
            if dp not in dmap:
                if dp is None and any(parse_number(c) is not None for c in r.get("cells") or []): unmapped.append({"page": page, "table": t.get("title") or "", "label": label})
                continue
            for (yr, is_target), raw in zip(cols, r.get("cells") or []):
                raw = (raw or "").strip()
                if not raw or yr is None: continue
                if is_target and dp != "SF02": continue          # a target column belongs to the target datapoint only
                dash = bool(DASH.match(raw))
                val = 0.0 if dash else parse_number(raw)
                if val is None and not dash: continue            # "N/A" and the like: nothing to record
                cells.append({"dp": dp, "year": yr, "value": val, "raw": raw, "unit": (r.get("unit") or "").strip(), "label": label,
                              "table": t.get("title") or "", "page": page, "kind": "table", "dash": dash, "quote": ""})
    for f in res.get("figures") or []:
        dp = f.get("datapoint_id")
        if dp not in dmap or not f.get("year"): continue
        val = parse_number(f.get("value") or "")
        if val is None: continue
        unit = (f.get("unit") or "").strip()
        if not unit:                                             # the unit often sits inside the value string: "IDR166.2 trillion"
            m = re.search(r"(idr|rp|usd)?\s*[\d.,]+\s*(trillion|billion|million|triliun|miliar|juta|%)", _low(f.get("value")))
            unit = (("IDR " if m and (m.group(1) or "").lower() in ("idr", "rp") else "") + (m.group(2) if m else "")).strip()
        cells.append({"dp": dp, "year": int(f["year"]), "value": val, "raw": (f.get("value") or "").strip(), "unit": unit, "label": "", "table": "",
                      "page": page, "kind": "figure", "dash": False, "quote": (f.get("quote") or "").strip()})
    for s in res.get("statements") or []:
        if s.get("datapoint_id") in dmap and (s.get("answer") or "").strip():
            stmts.append({"dp": s["datapoint_id"], "answer": s["answer"].strip(), "quote": (s.get("quote") or "").strip(), "page": page})
    key = lambda x: inst_key(x.get("kind"), x.get("phase"), x.get("currency"), x.get("year_issued"))
    for i in res.get("instruments") or []:
        for f in INST_FIELDS:
            v = (i.get(f) or "").strip()
            if v: inst.append({"key": key(i), "field": f, "value": v, "page": page})
    for a in res.get("allocations") or []:
        for l in a.get("lines") or []:
            amt = first_number(l.get("amount"))
            if amt is None: continue
            alloc.append({"key": key(a), "as_of": (a.get("as_of") or "").strip(), "unit": (a.get("unit") or "").strip(), "total": first_number(a.get("total")),
                          "category": (l.get("category") or "").strip(), "basis": (l.get("basis") or "").strip(), "amount": amt,
                          "share": first_number(l.get("share")), "page": page})
    for m in res.get("impacts") or []:
        v = (m.get("value") or "").strip()
        if v: imp.append({"key": key(m), "project": (m.get("project") or "").strip(), "indicator": (m.get("indicator") or "").strip(), "value": v,
                          "unit": (m.get("unit") or "").strip(), "page": page})
    return cells, stmts, inst, alloc, imp, unmapped


INST_FIELDS = ["name", "nominal", "issue_date", "maturity", "series_tenor_coupon", "oversubscription", "framework", "minimum_allocation",
               "second_party_opinion", "external_review"]
ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4"}


def inst_key(kind, phase, currency, year):
    ph = _low(str(phase or "")).replace("phase", "").replace("tahap", "").strip()
    ph = ROMAN.get(ph, re.sub(r"\D", "", ph))
    return f"{kind or 'other'}|{(currency or '').upper()[:3]}|{ph}|{year or ''}"


def squash(s): return re.sub(r"[^a-z0-9]+", "", _low(s))


def same_num(a, b): return a is not None and b is not None and abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def compare_cells(c1, c2, page_text, layout, fy):
    """Pair the two readings of one page. A value printed for (datapoint, year) counts as agreed when both readings have it."""
    out = []
    groups = {}
    for n, cs in ((1, c1), (2, c2)):
        for c in cs: groups.setdefault((c["dp"], c["year"]), {1: [], 2: []})[n].append(c)
    for (dp, yr), g in groups.items():
        used2 = set()
        for a in g[1]:
            j = next((j for j, b in enumerate(g[2]) if j not in used2 and same_num(a["value"], b["value"])), None)
            if j is not None: used2.add(j)
            out.append({**a, "reading": "agree" if j is not None else "one"})
        for j, b in enumerate(g[2]):
            if j not in used2: out.append({**b, "reading": "one", "from_image": True})
        vals = {round(c["value"], 9) for c in g[1]} ^ {round(c["value"], 9) for c in g[2]}
        if g[1] and g[2] and vals:
            for c in out:
                if c["dp"] == dp and c["year"] == yr and c["reading"] == "one": c["reading"] = "differ"
    for c in out:
        # gate 1 (from the first pipeline): the figure as printed must be on the page text
        c["on_page"] = True if c["dash"] else bool(number_in_quote(num_token(c["raw"]), page_text))
        # gate 2: a quote, when given, must be on the page
        if c["kind"] == "figure": c["quote_ok"] = bool(c["quote"]) and quote_lines_on_page(c["quote"], page_text, layout or "")
        # check: column position in the table view against the model's year
        c["year_check"] = None
        if c["kind"] == "table" and layout and not c["dash"]:
            try:
                y, how, strong = year_of_value(layout, num_token(c["raw"]), "\n".join(x for x in re.split(r"\s+[-–—]\s+", c["label"]) if x.strip()))
                if y is not None and strong: c["year_check"] = (y == c["year"])
            except Exception: pass
    return out


def compare_simple(a1, a2, keyf, valf):
    """Generic pairing for statements, instrument fields and impacts."""
    out, used = [], set()
    for a in a1:
        j = next((j for j, b in enumerate(a2) if j not in used and keyf(a) == keyf(b) and valf(a) == valf(b)), None)
        if j is not None: used.add(j)
        other = [b for b in a2 if keyf(a) == keyf(b)]
        out.append({**a, "reading": "agree" if j is not None else ("differ" if other else "one")})
    for j, b in enumerate(a2):
        if j not in used: out.append({**b, "reading": "differ" if any(keyf(a) == keyf(b) for a in a1) else "one", "from_image": True})
    return out


# ------------------------------------------------------------------------------------------------ 4 choose
def usable(c): return c["reading"] == "agree" and c["on_page"] and c.get("year_check") is not False and c.get("quote_ok", True)


def choose(cells, dmap):
    """Per datapoint and year: one primary value among the agreed ones, and the list of other printed values."""
    by = {}
    for c in cells: by.setdefault((c["dp"], c["year"]), []).append(c)
    rows = {}
    for (dp, yr), cs in by.items():
        want = dmap[dp]["unit"]
        for c in cs: c["norm"] = to_unit(c["value"], c["unit"], want)
        good = [c for c in cs if usable(c)]
        prim, others, flags = None, [], []
        if good:
            # distinct values in the datapoint's unit; a rounded and an unrounded print of the same figure are one value
            good.sort(key=lambda c: (step(c), c["kind"] != "table", c["page"]))     # the most precise print first; the table before a sentence
            distinct = []
            for c in good:
                hit = next((d for d in distinct if same_figure(d[0], c)), None)
                (hit.append(c) if hit else distinct.append([c]))
            # the table figure is primary; among table figures, the one printed on most pages, then the first page
            distinct.sort(key=lambda g: (not any(x["kind"] == "table" for x in g), -len({x["page"] for x in g}), min(x["page"] for x in g)))
            group = distinct[0]
            prim = sorted(group, key=lambda c: (step(c), c["kind"] != "table", c["page"]))[0]
            if len(distinct) > 1:
                flags.append("printed differently elsewhere")
                others = [{"value": g[0]["value"], "raw": g[0]["raw"], "unit": g[0]["unit"], "pages": sorted({x["page"] for x in g}), "label": g[0]["label"] or g[0]["quote"][:80]} for g in distinct[1:]]

            pu, wu = _low(prim["unit"]), _low(want)
            if prim["unit"] and wu not in ("—", "") and squash(pu) != squash(wu) and not (("%" in pu) and ("%" in wu)):
                if not any(w in pu for w in SCALE) or not any(w in wu for w in SCALE): flags.append(f"unit as printed: {prim['unit']}")
        held = [c for c in cs if not usable(c)]
        why = sorted({("readings differ" if c["reading"] == "differ" else "one reading only" if c["reading"] == "one" else "figure not found on the page text" if not c["on_page"]
                       else "column position disagrees with the year" if c.get("year_check") is False else "quote not found on the page") for c in held})
        rows[(dp, yr)] = {"dp": dp, "year": yr, "primary": prim, "others": others, "flags": flags, "held": held, "held_why": why,
                          "pages": sorted({c["page"] for c in good})}
    return rows


def step(c):
    """Printed precision of a figure, in the datapoint's unit: 166.2 trillion under an IDR billion datapoint has a step of 100."""
    f = abs(c["norm"] / c["value"]) if c.get("norm") is not None and c["value"] else 1.0
    return f * 10 ** (-decimals(c["raw"]))


def same_figure(a, b):
    """True when two prints are one figure: equal, or one is the other rounded to its own precision (12,876 billion and 12.9 trillion;
    21.11% and 21.1%). When neither unit could be converted (tonnes against million tonnes), powers of a thousand are tried."""
    if a["norm"] is None or b["norm"] is None: return False
    if same_num(a["norm"], b["norm"]): return True
    if a["dash"] or b["dash"]: return False
    fine, coarse = (a, b) if step(a) <= step(b) else (b, a)
    ks = [1.0]
    if squash(a["unit"]) != squash(b["unit"]) and not any(w in _low(a["unit"]) + _low(b["unit"]) for w in ("idr", "rp", "usd", "%")): ks += [1e-3, 1e-6, 1e-9, 1e3, 1e6, 1e9]
    pairs = [(fine, coarse)] if len(ks) == 1 else [(a, b), (b, a)]      # unconverted units: precision cannot be compared, try both ways
    for f_, c_ in pairs:
        for k in ks:
            d = decimals(c_["raw"]); cf = abs(c_["norm"] / c_["value"]) if c_["value"] else 1.0
            if abs(round(f_["norm"] * k / cf, d) - c_["value"]) < 1e-9: return True
    return False


# ------------------------------------------------------------------------------------------------ 5 check
def run_checks(rows, alloc_snaps, years):
    v = lambda dp, y: (rows.get((dp, y)) or {}).get("primary") and rows[(dp, y)]["primary"]["norm"]
    out = []
    cats = [f"KC{n:02d}" for n in range(1, 13)]
    for y in years:
        vals = [v(c, y) for c in cats]; tot = v("SF01", y)
        if tot is not None and all(x is not None for x in vals):
            diff = sum(vals) - tot
            out.append({"id": "C1", "name": "The twelve categories add up to the printed total", "year": y, "ok": abs(diff) < 0.5,
                        "detail": f"categories {sum(vals):,.0f}; printed total {tot:,.0f}; difference {diff:,.0f}", "cells": cats + ["SF01"]})
        elif tot is not None:
            out.append({"id": "C1", "name": "The twelve categories add up to the printed total", "year": y, "ok": None,
                        "detail": "not run: " + ", ".join(c for c, x in zip(cats, vals) if x is None) + " missing", "cells": []})
        for dp, parts, name in (("SF04", cats[:10], "Green portfolio equals categories 1 to 10"), ("SF06", ["KC11", "KC12"], "Social portfolio equals MSME plus other")):
            p = (rows.get((dp, y)) or {}).get("primary"); pv = [v(c, y) for c in parts]
            if p and all(x is not None for x in pv):
                st = step(p)                                         # printed precision, in IDR billion
                diff = sum(pv) - p["norm"]
                out.append({"id": "C2", "name": name, "year": y, "ok": abs(diff) <= st / 2 + 1e-6,
                            "detail": f"parts {sum(pv):,.0f}; printed {p['norm']:,.0f} (to the nearest {st:,.0f}); difference {diff:,.0f}", "cells": parts + [dp]})
    for (dp, y), r in sorted(rows.items()):
        if r["others"]:
            alt = "; ".join(f"{shown(o['raw'], o['unit'])} (p. {', '.join(map(str, o['pages']))})" for o in r["others"])
            out.append({"id": "C3", "name": "One figure, printed differently on another page", "year": y, "ok": False,
                        "detail": f"{dp}: primary {shown(r['primary']['raw'], r['primary']['unit'])} (p. {r['primary']['page']}); also {alt}", "cells": [dp]})
    for s in alloc_snaps:
        if s["total"] is not None:
            d = sum(l["amount"] for l in s["lines"]) - s["total"]
            out.append({"id": "C5", "name": "Bond allocation lines add up to the printed total", "year": None, "ok": abs(d) < 0.5,
                        "detail": f"{s['name']} as of {s['as_of'] or 'date not printed'}: lines {sum(l['amount'] for l in s['lines']):,.0f}; printed {s['total']:,.0f}; difference {d:,.0f}", "cells": []})
        sh = [l["share"] for l in s["lines"] if l["share"] is not None]
        if len(sh) == len(s["lines"]) and sh:
            out.append({"id": "C5", "name": "Bond allocation shares add up to 100%", "year": None, "ok": abs(sum(sh) - 100) <= 1.0,
                        "detail": f"{s['name']} as of {s['as_of'] or 'date not printed'}: shares add to {sum(sh):g}%", "cells": []})
    return out


# ------------------------------------------------------------------------------------------------ 6 score
def score(rows, key, dmap):
    res = {"hit": 0, "not_chosen": 0, "held": 0, "wrong": 0, "missing": 0, "total": len(key), "items": []}
    for k in key:
        r = rows.get((k["id"], k["year"]))
        want = to_unit(float(k["value"]), k["unit"], dmap[k["id"]]["unit"])
        kd = decimals(f"{k['value']:g}")
        def same(value, raw, unit):
            if same_num(to_unit(value, unit, dmap[k["id"]]["unit"]), want): return True
            if squash(unit) != squash(k["unit"]): return False
            d = min(kd, decimals(raw))                           # compare at the coarser of the two printed precisions
            return abs(round(value, d) - round(float(k["value"]), d)) < 1e-9
        p = r and r["primary"]
        if r is None: st = "missing"
        elif p and same(p["value"], p["raw"], p["unit"]): st = "hit"
        elif p and any(same(o["value"], o["raw"], o["unit"]) for o in r["others"]): st = "not_chosen"
        elif not p and any(same(c["value"], c["raw"], c["unit"]) for c in r["held"]): st = "held"
        elif not p: st = "missing"
        else: st = "wrong"
        res[st] += 1
        if st != "hit":
            res["items"].append({"id": k["id"], "year": k["year"], "status": st, "key": f"{k['value']:g} {k['unit']} (p. {k['page']})",
                                 "run": f"{shown(p['raw'], p['unit'])} (p. {p['page']})" if p else ("; ".join(r["held_why"]) if r else "")})
    return res


def score_alloc(snaps, key):
    out = []
    for k in key:
        want = sorted(parse_number(str(l["amount"])) for l in k["lines"])
        got = next((s for s in snaps if sorted(l["amount"] for l in s["lines"]) == want), None)
        out.append({"snapshot": f"{k['instrument']} as of {k['asOf']}", "found": bool(got), "page": got and got["pages"]})
    return out


# ------------------------------------------------------------------------------------------------ assemble
KIND_NAME = {"green_bond": "Green Bond", "social_bond": "Social Bond", "sustainability_bond": "Sustainability Bond", "sustainability_linked": "Sustainability-linked facility",
             "repo": "ESG Repo", "loan_facility": "Loan facility", "other": "Other instrument"}


def merge_keys(records):
    """Pages name the same bond with more or less detail (currency missing, phase missing). A key with a gap joins the one fuller key it fits."""
    keys = sorted({r["key"] for r in records}, key=lambda k: -sum(bool(x) for x in k.split("|")))
    full = []
    remap = {}
    for k in keys:
        a = k.split("|")
        fit = [f for f in full if f.split("|")[0] == a[0] and all(not x or x == y for x, y in zip(a[1:], f.split("|")[1:]))]
        if len(fit) == 1 and fit[0] != k: remap[k] = fit[0]
        elif k not in full: full.append(k)
    for r in records: r["key"] = remap.get(r["key"], r["key"])
    return records


def inst_name(key):
    k, cur, ph, yr = key.split("|")
    return " ".join(x for x in [KIND_NAME.get(k, k), cur, f"Phase {ph}" if ph else "", f"({yr})" if yr else ""] if x)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", default="reports/BMRI_SR_2025.pdf"); ap.add_argument("--ticker", default="BMRI"); ap.add_argument("--fy", type=int, default=2025)
    ap.add_argument("--budget", type=float, default=5.0); ap.add_argument("--max-pages", type=int, default=60); ap.add_argument("--pages", default="")
    ap.add_argument("--locate-only", action="store_true"); ap.add_argument("--replay", default=""); ap.add_argument("--no-db", action="store_true")
    ap.add_argument("--reprocess", default="", help="a stored run under taxonomy/green-financing/runs/: recompute everything after the readings, no model calls")
    a = ap.parse_args()
    import pymupdf as fitz
    spec = json.loads(DEFS.read_text()); defs = spec["datapoints"]; dmap = {d["id"]: d for d in defs}
    prior = json.loads((ROOT / a.reprocess).read_text()) if a.reprocess else None
    if prior: a.doc, a.ticker, a.fy, a.budget = prior["run"]["doc"], prior["run"]["ticker"], prior["run"]["fy"], prior["run"]["budget"]
    pdf = fitz.open(ROOT / a.doc)
    pages = clean_document(pdf); pmap = {p["page"]: p for p in pages}
    chosen = locate(pages, defs, a.max_pages)
    if prior: a.pages = ",".join(str(p) for p in prior["run"]["pages"])
    if a.pages:
        only = [int(x) for x in a.pages.split(",")]
        chosen = [c for c in chosen if c["page"] in only] + [{"page": p, "score": 0, "datapoints": [], "bond": 0, "policy": 0, "table": bool(pmap[p]["layout"])} for p in only if p not in {c["page"] for c in chosen}]
    print(f"{a.doc}: {len(pages)} pages; {len(chosen)} chosen: {sorted(c['page'] for c in chosen)}", flush=True)
    if a.locate_only:
        for c in chosen: print(f"  p.{c['page']:>4} score {c['score']:>5} table={c['table']} bond={c['bond']} policy={c.get('policy', 0)} datapoints={len(c['datapoints'])}")
        return

    run_id = "gpf_" + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S") + "_" + uuid.uuid4().hex[:6]
    started = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    replay = json.loads(Path(a.replay).read_text()) if a.replay else (prior["readings"] if prior else None)
    lock = threading.Lock()
    def render(page_no, long_side=1568):
        with lock:
            pg = pdf[page_no - 1]; z = long_side / max(pg.rect.width, pg.rect.height, 1)
            return pg.get_pixmap(matrix=fitz.Matrix(z, z), alpha=False).tobytes("jpeg", jpg_quality=88)
    system = SYSTEM + "\n" + catalogue(defs)
    model = "replay"
    if replay is None:
        from llm import MODEL_EXTRACT, usage_cost
        model = MODEL_EXTRACT
    cost = 0.0; raw_out = {}; budget_hit = False; failed = []
    cells, stmts, inst, alloc, imp, unmapped = [], [], [], [], [], []
    bonds = {}
    jobs = [(c["page"], pmap[c["page"]]["clean"] or pmap[c["page"]]["raw"], pmap[c["page"]]["layout"], a.ticker, a.fy, system, render, replay) for c in chosen]
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        it = iter(jobs); live = {}
        def submit():
            nonlocal budget_hit
            if cost >= a.budget: budget_hit = True; return
            j = next(it, None)
            if j is not None: live[ex.submit(read_page, j)] = j[0]
        for _ in range(WORKERS): submit()
        while live:
            for fut in as_completed(list(live)):
                pg = live.pop(fut)
                try: page, passes = fut.result()
                except Exception as e:
                    failed.append(pg); print(f"  p.{pg}: failed ({type(e).__name__}: {e})", file=sys.stderr, flush=True); submit(); continue
                p = pmap[page]; text = (p["raw"] or "") + "\n" + (p["layout"] or "")
                fl = {}
                for n, res, usage, mode in passes:
                    if usage: cost += usage_cost(model, usage)
                    raw_out[f"{page}:{n}"] = res
                    fl[n] = flatten(page, res or EMPTY, dmap, a.fy)
                e6 = ([], [], [], [], [], [])
                f1, f2 = fl.get(1, e6), fl.get(2, e6)
                cc = compare_cells(f1[0], f2[0], text, p["layout"], a.fy)
                cells += cc
                # yes/no and category answers must match; for free-text answers two wordings of one fact are expected, so presence in both readings counts
                st = compare_simple(f1[1], f2[1], lambda x: x["dp"], lambda x: "" if dmap[x["dp"]]["type"] == "Text" else squash(x["answer"])[:40])
                for s in st: s["quote_ok"] = quote_lines_on_page(s["quote"], p["raw"] or "", p["layout"] or "", p["clean"] or "")
                stmts += st
                bonds[page] = (f1[2:5], f2[2:5])
                unmapped += [u for u in f1[5] if (u["page"], u["label"]) not in {(x["page"], x["label"]) for x in unmapped}]
                print(f"  p.{page}: {sum(c['reading'] == 'agree' for c in cc)}/{len(cc)} cells agree; {len(st)} statements; {len(f1[3])} allocation lines; cost so far ${cost:.2f}", flush=True)
                submit()
                break

    # ---- choose, check, score
    rows = choose(cells, dmap)
    # one page may name a bond in full and the next only as "the Green Bond": reconcile the names first, then compare the two readings
    merge_keys([r for b1, b2 in bonds.values() for part in (b1, b2) for lst in part for r in lst])
    for page in sorted(bonds):
        b1, b2 = bonds[page]
        inst += compare_simple(b1[0], b2[0], lambda x: (x["key"], x["field"]), lambda x: squash(x["value"]))
        alloc += compare_simple(b1[1], b2[1], lambda x: (x["key"], squash(x["as_of"]), squash(x["category"])[:24]), lambda x: x["amount"])
        imp += compare_simple(b1[2], b2[2], lambda x: (x["key"], squash(x["project"])[:20], squash(x["indicator"])[:24]), lambda x: squash(x["value"]))
    snaps = {}
    for l in alloc:
        if l["reading"] != "agree": continue
        s = snaps.setdefault((l["key"], squash(l["as_of"]), l["page"]), {"key": l["key"], "name": inst_name(l["key"]), "as_of": l["as_of"], "unit": l["unit"], "total": l["total"], "pages": [l["page"]], "lines": []})
        s["lines"].append({"category": l["category"], "basis": l["basis"], "amount": l["amount"], "share": l["share"]})
    snaps = list(snaps.values())
    # a chart that restates a dated allocation table without its date is the same snapshot, not a second one
    dated = [x for x in snaps if x["as_of"]]
    snaps = [x for x in snaps if x["as_of"] or not any(d["key"] == x["key"] and sorted(l["amount"] for l in d["lines"]) == sorted(l["amount"] for l in x["lines"]) for d in dated)]
    years = sorted({y for (_, y) in rows}, reverse=True)
    checks = run_checks(rows, snaps, years)
    failing = {(c, ch["year"]) for ch in checks if ch["ok"] is False and ch["id"] != "C3" for c in ch["cells"]}
    sc = score(rows, spec["answerKey"], dmap); sca = score_alloc(snaps, spec["allocationKey"])

    # ---- results file for the staff page
    def cell(r):
        p = r["primary"]
        if p and (r["dp"], r["year"]) in failing and "in a failed check" not in r["flags"]: r["flags"].append("in a failed check")
        if not p: return {"state": "held", "why": r["held_why"], "tried": sorted({f"{shown(c['raw'], c['unit'])} (p. {c['page']})" for c in r["held"]})[:4]}
        return {"state": "ok", "value": p["raw"], "unit": p["unit"], "page": p["page"], "kind": p["kind"], "label": p["label"] or p["quote"][:140], "dash": p["dash"],
                "flags": r["flags"], "others": [f"{shown(o['raw'], o['unit'])} (p. {', '.join(map(str, o['pages']))})" for o in r["others"]], "pages": r["pages"]}
    blocks = []
    num_years = [y for y in years if a.fy - 4 <= y <= a.fy]
    best_stmt = {}
    for s in sorted(stmts, key=lambda s: s["page"]):
        if s["reading"] == "agree" and s["quote_ok"]: best_stmt.setdefault(s["dp"], []).append(s)
    for d in defs:
        if not blocks or blocks[-1]["letter"] != d["block"]: blocks.append({"letter": d["block"], "name": d["blockName"], "rows": []})
        row = {"id": d["id"], "name": d["name"], "unit": d["unit"], "type": d["type"]}
        if d["type"] == "Number" and d["unit"] != "Year":
            row["years"] = {str(y): cell(rows[(d["id"], y)]) for y in num_years if (d["id"], y) in rows}
        else:
            ss = best_stmt.get(d["id"]) or []; alt = [x for x in stmts if x["dp"] == d["id"]]
            if not ss and d["type"] == "Number":                         # a year printed in a sentence (net zero target year)
                c = next((r for (dp, _), r in rows.items() if dp == d["id"] and r["primary"]), None)
                if c: ss = [{"answer": c["primary"]["raw"], "quote": c["primary"]["quote"], "page": c["primary"]["page"]}]
            seen = {}
            for x in ss: seen.setdefault(squash(x["answer"])[:40] if d["type"] != "Text" else squash(x["quote"])[:60], x)
            ans = list(seen.values())
            s = ans[0] if ans else None
            row["statement"] = ({"state": "ok", "answer": s["answer"], "quote": s["quote"][:400], "page": s["page"],
                                 "more": [{"answer": x["answer"], "quote": x["quote"][:300], "page": x["page"]} for x in ans[1:8]],
                                 "conflict": d["type"] != "Text" and len(ans) > 1} if s else
                                {"state": "held", "why": sorted({"readings differ" if x["reading"] == "differ" else "one reading only" if x["reading"] == "one" else "quote not found on the page" for x in alt})} if alt else None)
        blocks[-1]["rows"].append(row)
    instruments = []
    for k in sorted({r["key"] for r in inst}, key=lambda k: (-sum(bool(x) for x in k.split("|")), k)):
        fields = []
        for f in INST_FIELDS:
            vs = [r for r in inst if r["key"] == k and r["field"] == f]
            ok = [r for r in vs if r["reading"] == "agree"]
            if not vs: continue
            distinct = {}
            for r in ok: distinct.setdefault(squash(r["value"]), []).append(r)
            groups = sorted(distinct.values(), key=lambda g: (-len(g), g[0]["page"]))
            fields.append({"field": f.replace("_", " "), "value": groups[0][0]["value"] if groups else None, "pages": sorted({r["page"] for r in groups[0]}) if groups else [],
                           "others": [] if f == "name" else [f"{g[0]['value']} (p. {', '.join(str(x['page']) for x in sorted(g, key=lambda x: x['page']))})" for g in groups[1:]],
                           "held": not groups})
        instruments.append({"key": k, "name": inst_name(k), "identified": all(k.split("|")[i] for i in (0, 1, 3)), "fields": fields,
                            "impacts": [{"project": m["project"], "indicator": m["indicator"], "value": m["value"], "unit": m["unit"], "page": m["page"]} for m in imp if m["key"] == k and m["reading"] == "agree"]})
    agree = sum(c["reading"] == "agree" for c in cells)
    finished = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    result = {
        "run": {"id": run_id, "doc": a.doc, "ticker": a.ticker, "fy": a.fy, "model": model, "prompt": PROMPT_VERSION, "started": started, "finished": finished,
                "pagesChosen": len(chosen), "pagesRead": len(raw_out) // 2 if raw_out else 0, "pagesFailed": sorted(failed), "cost": round(cost, 2), "budget": a.budget,
                "status": "budget reached" if budget_hit and len(raw_out) // 2 < len(chosen) else "complete", "definitions": spec["version"],
                "pages": sorted(int(k.split(":")[0]) for k in raw_out if k.endswith(":1"))},
        "totals": {"cells": len(cells), "agree": agree, "differ": sum(c["reading"] == "differ" for c in cells), "one": sum(c["reading"] == "one" for c in cells),
                   "notOnPage": sum(not c["on_page"] for c in cells), "yearCheckFailed": sum(c.get("year_check") is False for c in cells),
                   "primary": sum(bool(r["primary"]) for r in rows.values()), "held": sum(not r["primary"] for r in rows.values()),
                   "datapointsWithValue": len({dp for (dp, _), r in rows.items() if r["primary"]} | set(best_stmt))},
        "score": {k: v for k, v in sc.items()}, "scoreAllocations": sca,
        "years": [str(y) for y in num_years], "blocks": blocks, "instruments": instruments,
        "allocations": [{"name": s["name"], "asOf": s["as_of"], "unit": s["unit"], "total": s["total"], "page": s["pages"][0], "lines": s["lines"]} for s in sorted(snaps, key=lambda s: (s["key"], s["pages"]))],
        "checks": checks,
        "unmapped": unmapped[:300],
    }
    if prior:                                                    # same readings, later code: keep the run's identity and cost
        keep = prior["run"]; run_id = keep["id"]
        result["run"].update({k: keep[k] for k in ("id", "model", "prompt", "started", "finished", "cost", "status", "pagesChosen", "pagesRead", "pagesFailed")})
        result["run"]["reprocessed"] = finished
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n")
    if replay is None:
        RUNS.mkdir(parents=True, exist_ok=True)
        (RUNS / f"{run_id}.json").write_text(json.dumps({"run": result["run"], "readings": raw_out}, ensure_ascii=False) + "\n")
    print(f"\n{run_id}: {result['run']['pagesRead']} pages read, ${cost:.2f}; cells {agree}/{len(cells)} agree; primary values {result['totals']['primary']}, held {result['totals']['held']}")
    print(f"score against {sc['total']} hand-read figures: {sc['hit']} match, {sc['not_chosen']} printed elsewhere, {sc['held']} held, {sc['wrong']} different, {sc['missing']} missing")
    for i in sc["items"][:60]: print(f"   {i['status']:<11} {i['id']} {i['year']}  key {i['key']}  run {i['run']}")
    for c in checks:
        if c["ok"] is False: print(f"   check {c['id']} {c['year'] or ''}: {c['detail']}")
    if not a.no_db and (replay is None or prior) and os.environ.get("DATABASE_URL"):
        try: store(run_id, result, cells, stmts, inst, alloc, imp, dmap)
        except Exception as e: print(f"database write failed ({type(e).__name__}: {e}); the results file was written", file=sys.stderr)


def store(run_id, result, cells, stmts, inst, alloc, imp, dmap):
    from common import db
    r = result["run"]
    with db() as con, con.cursor() as cur:
        cur.execute("delete from gpf_runs where run_id=%s", (run_id,))          # a reprocessed run replaces its own rows
        cur.execute("""insert into gpf_runs (run_id, doc, ticker, fy, model, prompt_version, definitions_version, pages_read, cost_usd, status, started_at, finished_at, summary)
                       values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (run_id, r["doc"], r["ticker"], r["fy"], r["model"], r["prompt"], r["definitions"], r["pagesRead"], r["cost"], r["status"], r["started"], r["finished"],
                     json.dumps({"totals": result["totals"], "score": {k: v for k, v in result["score"].items() if k != "items"}})))
        prim = {(b_row["id"], y): c for b in result["blocks"] for b_row in b["rows"] for y, c in (b_row.get("years") or {}).items() if c["state"] == "ok"}
        for c in cells:
            p = prim.get((c["dp"], str(c["year"])))
            is_p = bool(p and p["value"] == c["raw"] and p["page"] == c["page"] and c["reading"] == "agree")
            cur.execute("""insert into gpf_readings (run_id, kind, block, datapoint_id, year, value_num, value_raw, unit_printed, label, table_title, page, quote, reading, on_page, year_check, is_primary)
                           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                        (run_id, "yearly_figure", dmap[c["dp"]]["block"], c["dp"], c["year"], c["value"], c["raw"], c["unit"], c["label"], c["table"], c["page"], c["quote"], c["reading"], c["on_page"], c.get("year_check"), is_p))
        for s in stmts:
            cur.execute("""insert into gpf_readings (run_id, kind, block, datapoint_id, answer, page, quote, reading, on_page, is_primary)
                           values (%s,'policy_statement',%s,%s,%s,%s,%s,%s,%s,false)""", (run_id, dmap[s["dp"]]["block"], s["dp"], s["answer"], s["page"], s["quote"], s["reading"], s["quote_ok"]))
        for i in inst:
            cur.execute("insert into gpf_instrument_fields (run_id, instrument_key, field, value, page, reading) values (%s,%s,%s,%s,%s,%s)", (run_id, i["key"], i["field"], i["value"], i["page"], i["reading"]))
        for l in alloc:
            cur.execute("""insert into gpf_allocation_lines (run_id, instrument_key, as_of, category, basis, amount, unit, share, printed_total, page, reading)
                           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", (run_id, l["key"], l["as_of"], l["category"], l["basis"], l["amount"], l["unit"], l["share"], l["total"], l["page"], l["reading"]))
        for m in imp:
            cur.execute("insert into gpf_impacts (run_id, instrument_key, project, indicator, value, unit, page, reading) values (%s,%s,%s,%s,%s,%s,%s,%s)",
                        (run_id, m["key"], m["project"], m["indicator"], m["value"], m["unit"], m["page"], m["reading"]))
        con.commit()
    print(f"stored in gpf_* tables: {len(cells)} figure readings, {len(stmts)} statements, {len(inst)} bond fields, {len(alloc)} allocation lines, {len(imp)} impacts")


if __name__ == "__main__":
    main()
