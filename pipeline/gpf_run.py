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
COMPANIES = ROOT / "taxonomy/green-financing/companies.json"
PROMPT_VERSION = "g1.0"
DATASET = "gpf"                 # which dataset this run is for; use_dataset() swaps the settings below for another one
RUN_PREFIX = "gpf"              # stored run files are <prefix>_<time>_<id>.json
TARGET_DPS = {"SF02"}           # datapoints that are themselves a target: the only ones a "target" column is read into
STRONG = []                     # patterns that make a page worth reading on their own (none for this dataset)
SKIP_PAGE = None                # function(raw page text) -> True for pages never read (none for this dataset)
TAKE = None                     # function(datapoints hit, hit counts, has table) -> True to read the page; None = the default rule
ROUTE = None                    # function(datapoint id, printed unit) -> datapoint id, for datapoints told apart by their unit
WIDEST = set()                  # datapoints printed in nested tables (a narrower group, then a wider one): the largest on a page is the datapoint
ANALYSIS = "gpf_analysis"       # module whose build() turns the combined figures into the public analysis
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
        if SKIP_PAGE and SKIP_PAGE(p["raw"], p["page"], len(pages)): continue
        hit = {i: sum(k in t for k in ks) for i, ks in kws.items()}
        dps = sorted(i for i, n in hit.items() if n)
        bond = sum(w in t for w in BOND_WORDS)
        policy = sum(w in t for w in POLICY_WORDS) if any(w in t for w in FOSSIL) else 0
        score = len(dps) + sum(min(n, 3) for n in hit.values()) * 0.5 + (3 if p["layout"] else 0) + bond * 1.5 + (6 if policy >= 2 else 0)
        take = TAKE(dps, hit, bool(p["layout"])) if TAKE else (len(dps) >= 5 or (p["layout"] and len(dps) >= 3) or bond >= 3 or (p["layout"] and bond >= 2) or policy >= 2)
        if not take and STRONG and any(rx.search(p["raw"] or "") for rx in STRONG): take = True; score += 2
        info[p["page"]] = {"page": p["page"], "score": round(score, 1), "datapoints": dps, "bond": bond, "policy": policy, "table": bool(p["layout"]), "take": take}
    for n in sorted(info):
        prev = info.get(n - 1)
        if not info[n]["take"] and prev and prev["take"] and prev["bond"] >= 2 and (info[n]["bond"] >= 1 or info[n]["table"]):
            info[n]["take"] = True; info[n]["score"] = max(info[n]["score"], prev["score"] - 1)
    if DATASET != "gpf":                                  # data tables run over several pages: a table page after a chosen table page continues it
        for n in sorted(info):
            prev = info.get(n - 1)
            if not info[n]["take"] and prev and prev["take"] and prev["table"] and info[n]["table"] and info[n]["datapoints"]:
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


ABBR = [(re.compile(r"\btn\b"), "trillion"), (re.compile(r"\bbn\b"), "billion"), (re.compile(r"\bmn\b"), "million")]


def scale_words(u):
    u = _low(u)
    for rx, w in ABBR: u = rx.sub(w, u)
    return u


def to_unit(value, printed_unit, want_unit):
    """Value in the datapoint's unit when both are rupiah amounts with a scale word; otherwise the value as printed."""
    if value is None: return None
    pu, wu = scale_words(printed_unit), scale_words(want_unit)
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


def ukind(unit, raw):
    """'pct', 'money' or None, from a unit or column header and the printed cell."""
    u = scale_words(unit)
    if "%" in (raw or "") or "%" in u or "percent" in u or "persen" in u: return "pct"
    if re.search(r"\b(idr|rp|usd)\b|rupiah|billion|million|trillion|miliar|milyar|juta|triliun", u): return "money"
    return None


def head_words(head):
    return [w for w in (squash(x) for x in re.sub(r"20\d\d\*?\)?", " ", head or "").split()) if w]


ID_MONTH = {"januari": "January", "februari": "February", "maret": "March", "mei": "May", "juni": "June", "juli": "July", "agustus": "August",
            "oktober": "October", "desember": "December", "nopember": "November"}


def clean_asof(s):
    """'Per Desember 2024' and 'Desember 2024' are one date: the lead-in word is dropped and Indonesian month names are written in English."""
    s = re.sub(r"^\s*(?:per|as of|as at|as per|posisi|per tanggal|tanggal)\s+", "", (s or "").strip(), flags=re.I)
    return re.sub(r"[A-Za-z]+", lambda m: ID_MONTH.get(m.group().lower(), m.group()), s).strip()


def flatten(page, res, dmap, fy):
    """One reading of a page -> lists of plain records."""
    cells, stmts, inst, alloc, imp, unmapped = [], [], [], [], [], []
    for t in res.get("tables") or []:
        heads = [h or "" for h in (t.get("columns") or [])]
        cols = [col_year(c) for c in heads]
        for r in t.get("rows") or []:
            dp = r.get("datapoint_id"); label = (r.get("label") or "").strip()
            if ROUTE and dp in dmap: dp = ROUTE(dp, (r.get("unit") or "") + " " + label)
            if dp not in dmap:
                if dp is None and any(parse_number(c) is not None for c in r.get("cells") or []): unmapped.append({"page": page, "table": t.get("title") or "", "label": label})
                continue
            unit = (r.get("unit") or "").strip()
            want = ukind(dmap[dp]["unit"], "")
            cand = {}
            for (yr, is_target), head, raw in zip(cols, heads, r.get("cells") or []):
                raw = (raw or "").strip()
                if not raw or yr is None: continue
                if is_target and dp not in TARGET_DPS: continue  # a target column belongs to the target datapoint only
                dash = bool(DASH.match(raw))
                # a percentage cell under a rupiah datapoint (or the reverse) is another measure printed beside it: "Value (Rp Billion)" and "% of total"
                got = ukind(head + " " + unit if not DASH.match(raw) and "%" not in raw else head, raw)
                if want and got and got != want and not dash: continue
                if want and dash and ukind(head, "") not in (None, want): continue
                val = 0.0 if dash else parse_number(raw)
                if val is None and not dash: continue            # "N/A" and the like: nothing to record
                cand.setdefault(yr, []).append({"dp": dp, "year": yr, "value": val, "raw": raw, "unit": unit, "label": label, "head": head,
                                                "table": t.get("title") or "", "page": page, "kind": "table", "dash": dash, "quote": ""})
            for yr, cs in cand.items():
                if len(cs) > 1:
                    # two columns for one year ("Certified" and "On progress"): keep the column whose header words are in the datapoint's name
                    name = squash(dmap[dp]["name"])
                    fit = [c for c in cs if any(len(w) >= 5 and w in name for w in head_words(c["head"]))]
                    if len(fit) != 1 and DATASET != "gpf":       # "2025 (GJ)" beside "2025 (tCO2e)": the column whose header carries the datapoint's unit
                        u = squash(dmap[dp]["unit"]); fit = [c for c in cs if u and u in squash(c["head"])]
                    if len(fit) != 1:
                        unmapped.append({"page": page, "table": t.get("title") or "", "label": f"{label} ({yr}: {len(cs)} columns, not attributed to {dp})"}); continue
                    cs = fit
                cells.append(cs[0])
    for f in res.get("figures") or []:
        dp = f.get("datapoint_id")
        if ROUTE and dp in dmap: dp = ROUTE(dp, (f.get("unit") or "") + " " + (f.get("value") or ""))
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
            alloc.append({"key": key(a), "as_of": clean_asof(a.get("as_of")), "unit": (a.get("unit") or "").strip(), "total": first_number(a.get("total")),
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


def ref(c): return f"{c['src']} p. {c['page']}"


def refs(cs): return sorted({ref(c) for c in cs}, key=lambda r: (-int(re.search(r"(20\d\d)", r).group(1)) if re.search(r"(20\d\d)", r) else 0, r))


SPLIT_SUM = {"FN08"}   # printed as a rupiah row and a foreign-currency row with no total: the two rows are added, and the sum is marked as calculated


def add_split_sums(cs):
    """For SPLIT_SUM datapoints: where one table on one page carries two or more agreed rows for the same year, add a calculated total."""
    out = list(cs)
    groups = {}
    for c in cs:
        if c["dp"] in SPLIT_SUM and c["kind"] == "table" and usable(c): groups.setdefault((c["dp"], c["year"], c["src"], c["page"]), []).append(c)
    for (dp, yr, src, page), g in groups.items():
        g = list({(x["label"], x["raw"]): x for x in g}.values())
        if len(g) < 2: continue
        units = {squash(x["unit"]) for x in g}
        if len(units) != 1: continue
        tot = sum(x["value"] for x in g)
        out.append({**g[0], "value": tot, "raw": f"{tot:,.0f}", "label": " + ".join(x["label"] for x in g), "kind": "calculated", "reading": "agree", "on_page": True,
                    "year_check": None, "parts": [shown(x["raw"], x["unit"]) for x in g]})
        for x in g: x["part_of_sum"] = True
    return out


def ccy(u):
    """Currency named in a unit string: 'USD', 'IDR' or '' when none."""
    u = (u or "").lower()
    return "USD" if re.search(r"usd|us\$|\$|dollar", u) else "IDR" if re.search(r"\bidr|\brp|rupiah", u) else ""


def keep_widest(cs):
    """For WIDEST datapoints: where one report prints the datapoint for nested groups in separate tables, only the largest figure for a
    year is the datapoint. The narrower ones are kept in the readings but are not candidates and are not counted as conflicts."""
    top = {}
    for c in cs:
        if c["dp"] in WIDEST and c["value"] is not None: k = (c["dp"], c["year"], c["src"]); top[k] = max(top.get(k, c["value"]), c["value"])
    for c in cs:
        k = (c["dp"], c["year"], c["src"])
        if k in top and c["value"] is not None and c["value"] < 0.99 * top[k]: c["narrower"] = True
    # a figure one report shows to be a narrower group is the same narrower group when another report prints it without the wider table
    known = {(c["dp"], c["year"], round(c["value"], 6)) for c in cs if c.get("narrower")}
    for c in cs:
        if c["dp"] in WIDEST and c["value"] is not None and (c["dp"], c["year"], round(c["value"], 6)) in known: c["narrower"] = True
    return cs


def choose(cells, dmap):
    """Per datapoint and year: one primary value among the agreed ones, and every other printed value.
    Across documents the later report is primary; a different figure that only an earlier report printed is a restatement, not a conflict."""
    by = {}
    for c in keep_widest(add_split_sums(cells)): by.setdefault((c["dp"], c["year"]), []).append(c)
    rows = {}
    for (dp, yr), cs in by.items():
        want = dmap[dp]["unit"]
        for c in cs: c["norm"] = to_unit(c["value"], c["unit"], want)
        good = [c for c in cs if usable(c) and not c.get("narrower") and not (c.get("part_of_sum") and any(x["kind"] == "calculated" for x in cs))]
        prim, others, flags = None, [], []
        if good:
            good.sort(key=lambda c: (step(c), c["kind"] not in ("table", "calculated"), -c["fy"], c["page"]))
            distinct = []
            for c in good:
                hit = next((d for d in distinct if same_figure(d[0], c)), None)
                (hit.append(c) if hit else distinct.append([c]))
            # the latest report first; then a table over a sentence; then the figure printed on most pages
            distinct.sort(key=lambda g: (-max(x["fy"] for x in g), not any(x["kind"] in ("table", "calculated") for x in g), -len({ref(x) for x in g}), min(x["page"] for x in g)))
            group = distinct[0]
            prim = sorted(group, key=lambda c: (-c["fy"], step(c), c["kind"] not in ("table", "calculated"), c["page"]))[0]
            top = max(x["fy"] for x in group)
            for g in distinct[1:]:
                earlier = max(x["fy"] for x in g) < top
                in_table = any(x["kind"] in ("table", "calculated") for x in g)
                # an earlier report's rounded headline ("IDR1.1 trillion") beside a later table figure is context, not a restatement
                kind = ("restated" if in_table else "context") if earlier else "conflict"
                # a smaller figure in an earlier report may be a narrower group read without its wider table: it is listed, not called a restatement
                if earlier and dp in WIDEST and g[0]["norm"] is not None and prim["norm"] is not None and g[0]["norm"] < prim["norm"]: kind = "context"
                if ccy(g[0]["unit"]) != ccy(prim["unit"]) and ccy(g[0]["unit"]) and ccy(prim["unit"]): kind = "other currency"   # IDR6.6 trillion beside USD397 million is one figure in two currencies
                others.append({"value": g[0]["value"], "raw": g[0]["raw"], "unit": g[0]["unit"], "refs": refs(g), "restated": kind == "restated", "kind": kind,
                               "label": g[0]["label"] or g[0]["quote"][:80]})
            if any(o["kind"] == "conflict" for o in others): flags.append("printed differently elsewhere")
            if any(o["kind"] == "restated" for o in others): flags.append("restated: an earlier report printed a different figure")
            if prim["kind"] == "calculated": flags.append("calculated: " + " + ".join(prim["parts"]))
            pu, wu = _low(prim["unit"]), _low(want)
            if not prim["unit"] and wu not in ("—", "") and not prim["dash"]: flags.append("no unit printed")
            elif prim["unit"] and wu not in ("—", "") and squash(pu) != squash(wu) and not (("%" in pu) and ("%" in wu)):
                if not any(w in pu for w in SCALE) or not any(w in wu for w in SCALE): flags.append(f"unit as printed: {prim['unit']}")
        held = [c for c in cs if not usable(c)]
        why = sorted({("readings differ" if c["reading"] == "differ" else "one reading only" if c["reading"] == "one" else "figure not found on the page text" if not c["on_page"]
                       else "column position disagrees with the year" if c.get("year_check") is False else "quote not found on the page") for c in held})
        rows[(dp, yr)] = {"dp": dp, "year": yr, "primary": prim, "others": others, "flags": flags, "held": held, "held_why": why, "refs": refs(good)}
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
    if DATASET != "gpf" and not (a["dash"] or b["dash"]) and abs(a["norm"] - b["norm"]) <= max(step(a), step(b)) + 1e-9 and abs(a["norm"] - b["norm"]) <= 2e-6 * max(abs(a["norm"]), abs(b["norm"])): return True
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
GROUPINGS = [  # banks differ on which side category 11 (other environmentally friendly activities) is counted
    {"green": 10, "social": ["KC11", "KC12"], "green_name": "Green portfolio equals categories 1 to 10", "social_name": "Social portfolio equals MSME plus other"},
    {"green": 11, "social": ["KC12"], "green_name": "Green portfolio equals categories 1 to 11", "social_name": "Social portfolio equals the MSME category"},
]


def _c2(rows, y, dp, parts):
    """Printed portfolio against the sum of its categories: (ok, detail) or None when a figure is missing."""
    prim = lambda d: (rows.get((d, y)) or {}).get("primary")
    p = prim(dp); ps = [prim(c) for c in parts]
    if not p or any(x is None or x["norm"] is None for x in ps): return None
    st = step(p); tot = sum(x["norm"] for x in ps); diff = tot - p["norm"]
    room = (st + sum(step(x) for x in ps)) / 2                # every part is rounded too, as in C1
    return abs(diff) <= max(st / 2, room) + 1e-6, f"parts {tot:,.0f}; printed {p['norm']:,.0f} (to the nearest {st:,.0f}); difference {diff:,.0f}"


def green_grouping(rows, years):
    """Which grouping the bank's own printed green and social portfolios tie to: (index into GROUPINGS, True when a tie was found)."""
    cats = [f"KC{n:02d}" for n in range(1, 13)]; votes = [0, 0]
    for y in years:
        for i, g in enumerate(GROUPINGS):
            for dp, parts in (("SF04", cats[:g["green"]]), ("SF06", g["social"])):
                r = _c2(rows, y, dp, parts)
                if r and r[0]: votes[i] += 1
    return (1 if votes[1] > votes[0] else 0), max(votes) > 0


def consistency_checks(rows):
    """C3 and C4, the same for every dataset: one figure printed with different values, and a figure a later report restated."""
    out = []
    for (dp, y), r in sorted(rows.items()):
        p = r["primary"]
        conf = [o for o in r["others"] if o["kind"] == "conflict"]; rest = [o for o in r["others"] if o["kind"] == "restated"]
        alt = lambda os: "; ".join(f"{shown(o['raw'], o['unit'])} ({', '.join(o['refs'])})" for o in os)
        if conf:
            out.append({"id": "C3", "name": "One figure, printed differently in the same report or a report of the same year", "year": y, "ok": False,
                        "detail": f"{dp}: primary {shown(p['raw'], p['unit'])} ({ref(p)}); also {alt(conf)}", "cells": [dp]})
        if rest:
            out.append({"id": "C4", "name": "Figure restated in a later report", "year": y, "ok": None, "result": "Restated",
                        "detail": f"{dp}: {shown(p['raw'], p['unit'])} ({ref(p)}); earlier {alt(rest)}", "cells": [dp]})
    return out


def run_checks(rows, alloc_snaps, years):
    v = lambda dp, y: (rows.get((dp, y)) or {}).get("primary") and rows[(dp, y)]["primary"]["norm"]
    out = []
    cats = [f"KC{n:02d}" for n in range(1, 13)]
    grp = GROUPINGS[green_grouping(rows, years)[0]]
    for y in years:
        vals = [v(c, y) for c in cats]; tot = v("SF01", y)
        if tot is not None and all(x is not None for x in vals):
            diff = sum(vals) - tot
            # each printed figure is rounded, so the sum of twelve can sit a few units from the printed total without any figure being wrong
            room = sum(step(rows[(c, y)]["primary"]) for c in cats + ["SF01"] if rows[(c, y)]["primary"]["norm"]) / 2
            out.append({"id": "C1", "name": "The twelve categories add up to the printed total", "year": y, "ok": abs(diff) < 0.5 or abs(diff) <= room,
                        "detail": f"categories {sum(vals):,.0f}; printed total {tot:,.0f}; difference {diff:,.0f}" + (" (within rounding)" if 0.5 <= abs(diff) <= room else ""), "cells": cats + ["SF01"]})
        elif tot is not None:
            out.append({"id": "C1", "name": "The twelve categories add up to the printed total", "year": y, "ok": None,
                        "detail": "not run: " + ", ".join(c for c, x in zip(cats, vals) if x is None) + " missing", "cells": []})
        for dp, parts, name in (("SF04", cats[:grp["green"]], grp["green_name"]), ("SF06", grp["social"], grp["social_name"])):
            r = _c2(rows, y, dp, parts)
            if r: out.append({"id": "C2", "name": name, "year": y, "ok": r[0], "detail": r[1], "cells": parts + [dp]})
    out += consistency_checks(rows)
    for s in alloc_snaps:
        if s["total"] is not None:
            d = sum(l["amount"] for l in s["lines"]) - s["total"]
            out.append({"id": "C5", "name": "Bond allocation lines add up to the printed total", "year": None, "ok": abs(d) < 0.5,
                        "detail": f"{s['name']} as of {s['as_of'] or 'date not printed'} ({s['refs'][0]}): lines {sum(l['amount'] for l in s['lines']):,.0f}; printed {s['total']:,.0f}; difference {d:,.0f}", "cells": []})
        sh = [l["share"] for l in s["lines"] if l["share"] is not None]
        if len(sh) == len(s["lines"]) and sh:
            out.append({"id": "C5", "name": "Bond allocation shares add up to 100%", "year": None, "ok": abs(sum(sh) - 100) <= 1.0,
                        "detail": f"{s['name']} as of {s['as_of'] or 'date not printed'} ({s['refs'][0]}): shares add to {sum(sh):g}%", "cells": []})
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
            d = min(kd, decimals(raw))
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
            res["items"].append({"id": k["id"], "year": k["year"], "status": st, "key": f"{k['value']:g} {k['unit']} (SR 2025 p. {k['page']})",
                                 "run": f"{shown(p['raw'], p['unit'])} ({ref(p)})" if p else ("; ".join(r["held_why"]) if r else "")})
    return res


def score_alloc(snaps, key):
    out = []
    for k in key:
        want = sorted(parse_number(str(l["amount"])) for l in k["lines"])
        got = next((s for s in snaps if sorted(l["amount"] for l in s["lines"]) == want), None)
        out.append({"snapshot": f"{k['instrument']} as of {k['asOf']}", "found": bool(got), "refs": got and got["refs"]})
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


DOC_TYPE = {"SR": "SR", "AR": "AR", "FIN": "FS", "GBR": "GBR", "SBR": "SBR"}


def doc_meta(path):
    """reports/BMRI_SBR_2025_REVIEW.pdf -> ticker BMRI, type SBR, fy 2025, label 'SBR 2025 review'."""
    stem = Path(path).stem.split("_")
    ticker, typ, fy = stem[0], stem[1], int(stem[2])
    extra = " ".join(x.lower() for x in stem[3:])
    return {"ticker": ticker, "type": typ, "fy": fy, "label": " ".join(x for x in [DOC_TYPE.get(typ, typ), str(fy), extra] if x)}


SECTOR = re.compile(r"sektor\s+ekonomi|economic\s+sector", re.I)
MINING = re.compile(r"\btambang\b|pertambangan|\bmining\b", re.I)


def choose_pages(path, pages, defs, max_pages):
    m = doc_meta(path)
    if m["type"] == "FIN" and DATASET == "gpf":          # financial statements: only the loans-by-economic-sector tables
        return [{"page": p["page"], "score": 0, "datapoints": ["FN08"], "bond": 0, "policy": 0, "table": bool(p["layout"])}
                for p in pages if SECTOR.search(p["raw"] or "") and MINING.search(p["raw"] or "")][:max_pages]
    if len(pages) <= 20:                                 # bond reports and reviews are short: read every page with text
        return [{"page": p["page"], "score": 0, "datapoints": [], "bond": 1, "policy": 0, "table": bool(p["layout"])}
                for p in pages if len((p["raw"] or "").strip()) >= 150]
    return locate(pages, defs, max_pages)


def submit_doc(path, spec, max_pages):
    """First half of a multi-report run: build the page requests of one report and submit them as batches without waiting.
    The requests are dropped once submitted, so memory holds one report's page images at a time. Returns the batch ids."""
    import pymupdf as fitz
    from llm import collecting, prefetch
    pdf = fitz.open(ROOT / path); pages = clean_document(pdf); pmap = {p["page"]: p for p in pages}
    chosen = choose_pages(path, pages, spec["datapoints"], max_pages); m = doc_meta(path)
    def render(page_no, long_side=1568):
        pg = pdf[page_no - 1]; z = long_side / max(pg.rect.width, pg.rect.height, 1)
        return pg.get_pixmap(matrix=fitz.Matrix(z, z), alpha=False).tobytes("jpeg", jpg_quality=88)
    system = SYSTEM + "\n" + catalogue(spec["datapoints"])
    with collecting() as reqs:
        for c in chosen:
            read_page((c["page"], pmap[c["page"]]["clean"] or pmap[c["page"]]["raw"], pmap[c["page"]]["layout"], m["ticker"], m["fy"], system, render, None))
    print(f"{path}: {len(pages)} pages; {len(chosen)} chosen; {len(reqs)} requests", flush=True)
    return prefetch(reqs, f"{RUN_PREFIX} {path}", wait=False)


def read_doc(path, spec, budget, max_pages, only_pages=None, replay=None):
    """Read one report with the model (or from stored readings). Returns the payload that is saved under runs/."""
    import pymupdf as fitz
    defs = spec["datapoints"]; m = doc_meta(path)
    pdf = fitz.open(ROOT / path)
    pages = clean_document(pdf); pmap = {p["page"]: p for p in pages}
    chosen = choose_pages(path, pages, defs, max_pages)
    if only_pages:
        chosen = [c for c in chosen if c["page"] in only_pages] + [{"page": p, "score": 0, "datapoints": [], "bond": 0, "policy": 0, "table": bool(pmap[p]["layout"])}
                                                                   for p in only_pages if p not in {c["page"] for c in chosen}]
    print(f"{path}: {len(pages)} pages; {len(chosen)} chosen: {sorted(c['page'] for c in chosen)}", flush=True)
    run_id = RUN_PREFIX + "_" + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S") + "_" + uuid.uuid4().hex[:6]
    started = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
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
    jobs = [(c["page"], pmap[c["page"]]["clean"] or pmap[c["page"]]["raw"], pmap[c["page"]]["layout"], m["ticker"], m["fy"], system, render, replay) for c in chosen]
    if replay is None:
        from llm import collecting, prefetch
        with collecting() as reqs:
            for j in jobs: read_page(j)
        prefetch(reqs, f"{RUN_PREFIX} {path}")
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        it = iter(jobs); live = {}
        def submit():
            nonlocal budget_hit
            if cost >= budget: budget_hit = True; return
            j = next(it, None)
            if j is not None: live[ex.submit(read_page, j)] = j[0]
        for _ in range(WORKERS): submit()
        while live:
            for fut in as_completed(list(live)):
                pg = live.pop(fut)
                try: page, passes = fut.result()
                except Exception as e:
                    failed.append(pg); print(f"  p.{pg}: failed ({type(e).__name__}: {e})", file=sys.stderr, flush=True); submit(); break
                for n, res, usage, mode in passes:
                    if usage: cost += usage_cost(model, usage)
                    raw_out[f"{page}:{n}"] = res or EMPTY
                print(f"  p.{page}: read; cost so far ${cost:.2f}", flush=True)
                submit()
                break
    read = sorted({int(k.split(":")[0]) for k in raw_out})
    finished = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    run = {"id": run_id, "doc": path, "label": m["label"], "ticker": m["ticker"], "fy": m["fy"], "type": m["type"], "model": model, "prompt": PROMPT_VERSION,
           "started": started, "finished": finished, "pagesChosen": len(chosen), "pagesRead": len(read), "pagesFailed": sorted(failed), "cost": round(cost, 2),
           "budget": budget, "status": "budget reached" if budget_hit and len(read) < len(chosen) else "complete", "definitions": spec["version"], "pages": read}
    # the page texts are kept with the readings, so later code can re-run the gates without the PDF
    pagetext = {str(p): {"raw": pmap[p]["raw"] or "", "clean": pmap[p]["clean"] or "", "layout": pmap[p]["layout"] or ""} for p in read}
    return {"run": run, "readings": raw_out, "pagetext": pagetext}


def process_doc(payload, dmap):
    """Stored readings of one report -> compared records, each tagged with its source document."""
    run = payload["run"]; m = doc_meta(run["doc"]); fy = run["fy"]
    R = payload["readings"]; T = payload["pagetext"]
    cells, stmts, bonds, unmapped = [], [], {}, []
    tag = lambda recs: [r.update({"src": m["label"], "fy": fy, "run_id": run["id"]}) or r for r in recs]
    for page in run["pages"]:
        t = T[str(page)]; text = t["raw"] + "\n" + t["layout"]
        f1 = flatten(page, R.get(f"{page}:1") or EMPTY, dmap, fy); f2 = flatten(page, R.get(f"{page}:2") or EMPTY, dmap, fy)
        for part in f1 + f2: tag(part)
        cells += compare_cells(f1[0], f2[0], text, t["layout"] or None, fy)
        st = compare_simple(f1[1], f2[1], lambda x: x["dp"], lambda x: "" if dmap[x["dp"]]["type"] == "Text" else squash(x["answer"])[:40])
        for s in st: s["quote_ok"] = quote_lines_on_page(s["quote"], t["raw"], t["layout"], t["clean"])
        stmts += st
        bonds[(m["label"], page)] = (f1[2:5], f2[2:5])
        unmapped += [u for u in f1[5] if (u["page"], u["label"]) not in {(x["page"], x["label"]) for x in unmapped}]
    return {"run": run, "cells": cells, "stmts": stmts, "bonds": bonds, "unmapped": unmapped}


def assemble(payloads, spec):
    defs = spec["datapoints"]; dmap = {d["id"]: d for d in defs}
    docs = [process_doc(p, dmap) for p in payloads]
    cells = [c for d in docs for c in d["cells"]]; stmts = [s for d in docs for s in d["stmts"]]
    bonds = {k: v for d in docs for k, v in d["bonds"].items()}
    rows = choose(cells, dmap)
    merge_keys([r for b1, b2 in bonds.values() for part in (b1, b2) for lst in part for r in lst])
    inst, alloc, imp = [], [], []
    for k in sorted(bonds, key=lambda k: (k[0], k[1])):
        b1, b2 = bonds[k]
        inst += compare_simple(b1[0], b2[0], lambda x: (x["key"], x["field"]), lambda x: squash(x["value"]))
        alloc += compare_simple(b1[1], b2[1], lambda x: (x["key"], squash(x["as_of"]), squash(x["category"])[:24]), lambda x: x["amount"])
        imp += compare_simple(b1[2], b2[2], lambda x: (x["key"], squash(x["project"])[:20], squash(x["indicator"])[:24]), lambda x: squash(x["value"]))
    snaps = {}
    for l in alloc:
        if l["reading"] != "agree": continue
        s = snaps.setdefault((l["key"], squash(l["as_of"]), l["src"], l["page"]), {"key": l["key"], "name": inst_name(l["key"]), "as_of": l["as_of"], "unit": l["unit"],
                                                                                   "total": l["total"], "refs": [ref(l)], "fy": l["fy"], "lines": []})
        s["lines"].append({"category": l["category"], "basis": l["basis"], "amount": l["amount"], "share": l["share"]})
    snaps = list(snaps.values())
    amounts = lambda x: sorted(l["amount"] for l in x["lines"])
    # the same snapshot printed in two documents (a bond report and the sustainability report) is one snapshot with two sources;
    # an undated chart restating a dated table is the same snapshot too
    merged = []
    for x in sorted(snaps, key=lambda x: (not x["as_of"], -x["fy"])):
        fits = lambda k1, k2: all(not u or not v or u == v for u, v in zip(k1.split("|"), k2.split("|")))     # "the Sustainability Bond USD" fits "Sustainability Bond USD (2021)"
        twin = next((y for y in merged if fits(y["key"], x["key"]) and amounts(y) == amounts(x) and (not x["as_of"] or squash(y["as_of"]) == squash(x["as_of"]))), None)
        if twin: twin["refs"] += [r for r in x["refs"] if r not in twin["refs"]]
        else: merged.append(x)
    snaps = merged
    all_years = sorted({y for (_, y) in rows}, reverse=True)
    top = max(p["run"]["fy"] for p in payloads)
    years = [y for y in all_years if 2020 <= y <= top]
    checks = run_checks(rows, snaps, years)
    failing = {(c, ch["year"]) for ch in checks if ch["ok"] is False and ch["id"] not in ("C3", "C4", "C6") for c in ch["cells"]}
    sc = score(rows, spec["answerKey"], dmap); sca = score_alloc(snaps, spec["allocationKey"])

    def cell(r):
        p = r["primary"]
        if p and (r["dp"], r["year"]) in failing and "in a failed check" not in r["flags"]: r["flags"].append("in a failed check")
        if not p: return {"state": "held", "why": r["held_why"], "tried": sorted({f"{shown(c['raw'], c['unit'])} ({ref(c)})" for c in r["held"]})[:4]}
        return {"state": "ok", "value": p["raw"], "unit": p["unit"], "ref": ref(p), "kind": p["kind"], "label": p["label"] or p["quote"][:140], "dash": p["dash"],
                "flags": r["flags"], "others": [f"{shown(o['raw'], o['unit'])} ({', '.join(o['refs'])}){'' if o['kind'] == 'conflict' else ' · earlier report' + (', outside a table' if o['kind'] == 'context' else '')}" for o in r["others"]], "refs": r["refs"]}
    blocks = []
    best = {}
    for s in sorted(stmts, key=lambda s: (-s["fy"], s["src"], s["page"])):
        if s["reading"] == "agree" and s["quote_ok"]: best.setdefault(s["dp"], []).append(s)
    for d in defs:
        if not blocks or blocks[-1]["letter"] != d["block"]: blocks.append({"letter": d["block"], "name": d["blockName"], "rows": []})
        row = {"id": d["id"], "name": d["name"], "unit": d["unit"], "type": d["type"]}
        if d["type"] == "Number" and d["unit"] != "Year":
            row["years"] = {str(y): cell(rows[(d["id"], y)]) for y in years if (d["id"], y) in rows}
        else:
            ss = best.get(d["id"]) or []; alt = [x for x in stmts if x["dp"] == d["id"]]
            if not ss and d["type"] == "Number":
                c = next((r for (dp, _), r in rows.items() if dp == d["id"] and r["primary"]), None)
                if c: ss = [{**c["primary"], "answer": c["primary"]["raw"]}]
            seen = {}
            for x in ss: seen.setdefault(squash(x["answer"])[:40] if d["type"] != "Text" else squash(x["quote"])[:60], x)
            ans = list(seen.values()); s = ans[0] if ans else None
            row["statement"] = ({"state": "ok", "answer": s["answer"], "quote": (s.get("quote") or "")[:400], "ref": ref(s),
                                 "more": [{"answer": x["answer"], "quote": (x.get("quote") or "")[:300], "ref": ref(x)} for x in ans[1:8]],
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
            groups = sorted(distinct.values(), key=lambda g: (-len(g), -max(x["fy"] for x in g)))
            fields.append({"field": f.replace("_", " "), "value": groups[0][0]["value"] if groups else None, "refs": refs(groups[0]) if groups else [],
                           "others": [] if f == "name" else [f"{g[0]['value']} ({', '.join(refs(g))})" for g in groups[1:]], "held": not groups})
        instruments.append({"key": k, "name": inst_name(k), "identified": all(k.split("|")[i] for i in (0, 1, 3)), "fields": fields,
                            "impacts": [{"project": m["project"], "indicator": m["indicator"], "value": m["value"], "unit": m["unit"], "ref": ref(m)} for m in imp if m["key"] == k and m["reading"] == "agree"]})
    runs = [p["run"] for p in payloads]
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    agree = sum(c["reading"] == "agree" for c in cells)
    result = {
        "run": {"combined": now, "docs": len(runs), "cost": round(sum(r["cost"] for r in runs), 2), "pagesRead": sum(r["pagesRead"] for r in runs),
                "pagesChosen": sum(r["pagesChosen"] for r in runs), "model": ", ".join(sorted({r["model"] for r in runs})), "prompt": PROMPT_VERSION, "definitions": spec["version"],
                "status": "complete" if all(r["status"] == "complete" for r in runs) else "incomplete"},
        "runs": [{k: r[k] for k in ("id", "doc", "label", "fy", "type", "model", "finished", "pagesChosen", "pagesRead", "pagesFailed", "cost", "budget", "status")} for r in sorted(runs, key=lambda r: (r["type"] != "SR", -r["fy"], r["label"]))],
        "totals": {"cells": len(cells), "agree": agree, "differ": sum(c["reading"] == "differ" for c in cells), "one": sum(c["reading"] == "one" for c in cells),
                   "notOnPage": sum(not c["on_page"] for c in cells), "yearCheckFailed": sum(c.get("year_check") is False for c in cells),
                   "primary": sum(bool(r["primary"]) for r in rows.values()), "held": sum(not r["primary"] for r in rows.values()),
                   "datapointsWithValue": len({dp for (dp, _), r in rows.items() if r["primary"]} | set(best))},
        "score": sc, "scoreAllocations": sca,
        "years": [str(y) for y in years], "blocks": blocks, "instruments": instruments,
        "allocations": [{"name": s["name"], "asOf": s["as_of"], "unit": s["unit"], "total": s["total"], "refs": s["refs"], "lines": s["lines"]}
                        for s in sorted(snaps, key=lambda s: (s["key"], -s["fy"], s["as_of"]))],
        "checks": checks,
        "unmapped": [{**u, "ref": f"{u.get('src', '')} p. {u['page']}"} for d in docs for u in d["unmapped"]][:300],
    }
    prim = {(r["dp"], r["year"], r["primary"]["src"], r["primary"]["page"], r["primary"]["raw"]) for r in rows.values() if r["primary"]}
    gi, tied = green_grouping(rows, years) if DATASET == "gpf" else (0, False)
    ctx = {"rows": rows, "snaps": snaps, "checks": checks, "instruments": instruments, "top": top, "greenCats": GROUPINGS[gi]["green"], "greenTied": tied}
    return result, docs, inst, alloc, imp, prim, dmap, ctx


def latest_payloads():
    """The latest stored run for each document, grouped by company: {ticker: [payload, ...]}."""
    by = {}
    for f in sorted(RUNS.glob(f"{RUN_PREFIX}_*.json")):
        p = json.loads(f.read_text())
        if "pagetext" not in p: print(f"{f.name}: no page texts stored; skipped (re-run that document)", file=sys.stderr); continue
        if not p["run"].get("pagesRead"): print(f"{f.name}: no pages read; skipped", file=sys.stderr); continue
        by[p["run"]["doc"]] = p
    out = {}
    for p in by.values(): out.setdefault(p["run"]["ticker"], []).append(p)
    return out


def report(result):
    sc = result["score"]; t = result["totals"]
    for r in result["runs"]: print(f"  {r['label']:<18} {r['pagesRead']:>3} pages  ${r['cost']:.2f}  {r['status']}")
    print(f"combined: {result['run']['docs']} documents, {result['run']['pagesRead']} pages, ${result['run']['cost']:.2f}; cells {t['agree']}/{t['cells']} agree; primary {t['primary']}, held {t['held']}")
    print(f"score against {sc['total']} hand-read figures: {sc['hit']} match, {sc['not_chosen']} printed elsewhere, {sc['held']} held, {sc['wrong']} different, {sc['missing']} missing")
    for i in sc["items"][:40]: print(f"   {i['status']:<11} {i['id']} {i['year']}  key {i['key']}  run {i['run']}")
    for c in result["checks"]:
        if c["ok"] is False or c.get("result"): print(f"   check {c['id']} {c['year'] or ''}: {c['detail']}")


def use_dataset(name):
    """Point the pipeline at another dataset: its definitions, stored runs, results file, page instructions, units and checks.
    The reader, the two-reading comparison, the gates and the choice of a primary figure are shared."""
    if name == "gpf": return
    import ce_profile as P
    if name == "hr":   # workforce by business and contractors' commodity mix, for the Hires stage. Tables with headcount per unit or per commodity
        use_dataset("tx"); base = ROOT / "taxonomy/hires"
        globals().update(DATASET="hr", RUN_PREFIX="hr", PROMPT_VERSION="h0.1", DEFS=base / "definitions.json", RUNS=base / "runs",
                         COMPANIES=base / "companies.json", OUT=ROOT / "lib/hr/run.json",
                         STRONG=[re.compile(r"(?i)(jumlah (karyawan|pegawai)|number of employees|total employees|headcount|karyawan baru|new (employee|hire))"),
                                 re.compile(r"(?i)(komoditas|commodity)[^\n]{0,120}(batubara|coal)[^\n]{0,120}(emas|gold|nikel|nickel|bauksit|bauxite)")],
                         TAKE=lambda dps, hit, table: max(hit.values(), default=0) >= 2 or (table and len(dps) >= 1))
        return
    if name == "rc":   # mine land: reclaimed and disturbed hectares. Its own three definitions, so a re-read prompts for these alone
        use_dataset("tx"); base = ROOT / "taxonomy/reclamation"
        globals().update(DATASET="rc", RUN_PREFIX="rc", PROMPT_VERSION="r0.1", DEFS=base / "definitions.json", RUNS=base / "runs",
                         COMPANIES=base / "companies.json", OUT=ROOT / "lib/rc/run.json",
                         STRONG=[re.compile(r"(?i)(reklamasi|reclam|revegeta|area terganggu|disturbed area|bukaan lahan)[^\n]{0,160}\d[\d.,]*\s*(ha\b|hektar|hectare)"),
                                 re.compile(r"(?i)\d[\d.,]*\s*(ha\b|hektar|hectare)[^\n]{0,160}(reklamasi|reclam|revegeta|terganggu|disturbed|bukaan)")],
                         TAKE=lambda dps, hit, table: max(hit.values(), default=0) >= 2)
        return
    if name == "tx":   # transition module: the climate reader's page handling, its own definitions, runs and results file
        me = sys.modules[__name__]; base = ROOT / "taxonomy/transition"
        globals().update(DATASET="tx", RUN_PREFIX="tx", PROMPT_VERSION="t0.1", ANALYSIS="tx_analysis", DEFS=base / "definitions.json", RUNS=base / "runs",
                         COMPANIES=base / "companies.json", OUT=ROOT / "lib/tx/run.json", SYSTEM=P.system(SYSTEM), TARGET_DPS=set(), SPLIT_SUM=set(),
                         GENERIC=GENERIC | P.GENERIC, BOND_WORDS=[], FOSSIL=[""], POLICY_WORDS=P.POLICY_WORDS + ["closure", "penutupan tambang", "reskilling", "non-coal", "non-batubara", "diversif", "pltu", "pkb", "serikat pekerja", "local hire", "tenaga kerja lokal"],
                         to_unit=P.to_unit, ukind=P.ukind, SKIP_PAGE=P.skip_page, ROUTE=lambda dp, unit: dp, WIDEST=set(),
                         # power plants are written as "2 x 110 MW" or named PLTU in running text: always read such pages
                         STRONG=list(P.STRONG) + [re.compile(r"\b\d\s*[x×]\s*\d{2,4}\s*MW", re.I), re.compile(r"\bPLTU\b"), re.compile(r"(?i)coal-fired (steam )?power plant")],
                         run_checks=lambda rows, snaps, years: [],
                         # few datapoints, often one sentence each: a page with two of them, or two keywords of one, is read
                         TAKE=lambda dps, hit, table: len(dps) >= 2 or max(hit.values(), default=0) >= 2)
        return
    me = sys.modules[__name__]
    base = ROOT / "taxonomy/climate-emissions"
    globals().update(DATASET="ce", RUN_PREFIX="ce", PROMPT_VERSION="c1.0", ANALYSIS="ce_analysis", DEFS=base / "definitions.json", RUNS=base / "runs",
                     COMPANIES=base / "companies.json", OUT=ROOT / "lib/ce/run.json", SYSTEM=P.system(SYSTEM), TARGET_DPS=set(), SPLIT_SUM=set(),
                     GENERIC=GENERIC | P.GENERIC, BOND_WORDS=[], FOSSIL=[""], POLICY_WORDS=P.POLICY_WORDS, to_unit=P.to_unit, ukind=P.ukind,
                     STRONG=P.STRONG, SKIP_PAGE=P.skip_page, ROUTE=P.route, WIDEST=P.WIDEST,
                     run_checks=lambda rows, snaps, years: P.run_checks(me, rows, years))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", default="", help="one or more PDFs under reports/, comma-separated; ticker and year are taken from the file name")
    ap.add_argument("--budget", type=float, default=5.0, help="spending cap per document, USD"); ap.add_argument("--max-pages", type=int, default=60)
    ap.add_argument("--pages", default=""); ap.add_argument("--locate-only", action="store_true"); ap.add_argument("--replay", default="")
    ap.add_argument("--combine-only", action="store_true", help="no model calls: combine the latest stored run of every document")
    ap.add_argument("--no-db", action="store_true")
    ap.add_argument("--dataset", default="gpf", choices=["gpf", "ce", "tx", "rc", "hr"], help="gpf = Green Project Financing; ce = Climate and Emissions; tx = transition module")
    a = ap.parse_args()
    use_dataset(a.dataset)
    spec = json.loads(DEFS.read_text())
    new = []
    paths = [x.strip() for x in a.doc.split(",") if x.strip()]
    if len(paths) > 1 and not (a.locate_only or a.replay or a.pages):
        # submit every report's pages first, then wait once: the batches run side by side instead of one report after another.
        # read_doc below then finds the answers stored and only assembles them.
        from llm import wait_for
        ids = []
        for path in paths: ids += submit_doc(path, spec, a.max_pages)
        wait_for(ids, f"{RUN_PREFIX} {len(paths)} reports")
    for path in paths:
        if a.locate_only:
            import pymupdf as fitz
            pages = clean_document(fitz.open(ROOT / path))
            ch = choose_pages(path, pages, spec["datapoints"], a.max_pages)
            print(f"{path}: {len(pages)} pages; {len(ch)} chosen: {sorted(c['page'] for c in ch)}"); continue
        replay = json.loads(Path(a.replay).read_text()) if a.replay else None
        only = [int(x) for x in a.pages.split(",")] if a.pages else None
        if a.budget <= 0 and replay is None: sys.exit("budget must be above 0 to read a document; use --combine-only to recombine stored runs")
        p = read_doc(path, spec, a.budget, a.max_pages, only, replay)
        if not p["run"]["pagesRead"]:
            print(f"{path}: no pages read; the run is not saved and the stored run for this document stays", file=sys.stderr); continue
        if replay is None:
            RUNS.mkdir(parents=True, exist_ok=True)
            (RUNS / f"{p['run']['id']}.json").write_text(json.dumps(p, ensure_ascii=False) + "\n")
        new.append(p)
    if a.locate_only: return
    groups = latest_payloads()
    if a.replay:
        groups = {}
        for p in new: groups.setdefault(p["run"]["ticker"], []).append(p)
    if not groups: sys.exit("no stored runs to combine")
    companies = json.loads(COMPANIES.read_text())
    pilot = next((t for t, c in companies.items() if c.get("pilot")), None)
    results, analyses, stored = {}, {}, [[], [], [], [], set()]
    for ticker in sorted(groups, key=lambda t: (t != pilot, t)):
        # the hand-read figures in the definitions workbook belong to the pilot company; other companies are not scored against them
        spec_t = spec if ticker == pilot else {**spec, "answerKey": [], "allocationKey": []}
        result, docs, inst, alloc, imp, prim, dmap, ctx = assemble(groups[ticker], spec_t)
        results[ticker] = result
        if not a.replay:
            build = __import__(ANALYSIS).build
            company = {"ticker": ticker, "name": ticker, **companies.get(ticker, {})}
            analyses[ticker] = an = build(ctx, dmap, result, company)
            print(f"{ticker} analysis: {len(an['charts'])} charts, {len(an['headline'])} headline indicators, {len(an['heldBack'])} items held back")
        print(f"== {ticker}"); report(result)
        stored[0] += docs; stored[1] += inst; stored[2] += alloc; stored[3] += imp; stored[4] |= prim
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=1) + "\n")
    if not a.replay: (OUT.parent / "analysis.json").write_text(json.dumps(analyses, ensure_ascii=False, indent=1) + "\n")
    if DATASET == "gpf" and not a.no_db and not a.replay and os.environ.get("DATABASE_URL"):       # the gpf_* tables hold Green Project Financing only
        try: store(*stored, dmap)
        except Exception as e: print(f"database write failed ({type(e).__name__}: {e}); the results file was written", file=sys.stderr)


def store(docs, inst, alloc, imp, prim, dmap):
    from common import db
    with db() as con, con.cursor() as cur:
        # the tables hold the runs that make up the current result; earlier runs stay in their files under runs/
        cur.execute("delete from gpf_runs where not (run_id = any(%s))", ([d["run"]["id"] for d in docs],))
        for d in docs:
            r = d["run"]; rid = r["id"]
            cur.execute("delete from gpf_runs where run_id=%s", (rid,))
            cur.execute("""insert into gpf_runs (run_id, doc, ticker, fy, model, prompt_version, definitions_version, pages_read, cost_usd, status, started_at, finished_at, summary)
                           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                        (rid, r["doc"], r["ticker"], r["fy"], r["model"], r["prompt"], r["definitions"], r["pagesRead"], r["cost"], r["status"], r["started"], r["finished"], json.dumps({"label": r["label"]})))
            for c in d["cells"]:
                cur.execute("""insert into gpf_readings (run_id, kind, block, datapoint_id, year, value_num, value_raw, unit_printed, label, table_title, page, quote, reading, on_page, year_check, is_primary)
                               values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                            (rid, "yearly_figure", dmap[c["dp"]]["block"], c["dp"], c["year"], c["value"], c["raw"], c["unit"], c["label"], c["table"], c["page"], c["quote"], c["reading"],
                             c["on_page"], c.get("year_check"), (c["dp"], c["year"], c["src"], c["page"], c["raw"]) in prim and c["reading"] == "agree"))
            for s in d["stmts"]:
                cur.execute("""insert into gpf_readings (run_id, kind, block, datapoint_id, answer, page, quote, reading, on_page, is_primary)
                               values (%s,'policy_statement',%s,%s,%s,%s,%s,%s,%s,false)""", (rid, dmap[s["dp"]]["block"], s["dp"], s["answer"], s["page"], s["quote"], s["reading"], s["quote_ok"]))
        for i in inst:
            cur.execute("insert into gpf_instrument_fields (run_id, instrument_key, field, value, page, reading) values (%s,%s,%s,%s,%s,%s)", (i["run_id"], i["key"], i["field"], i["value"], i["page"], i["reading"]))
        for l in alloc:
            cur.execute("""insert into gpf_allocation_lines (run_id, instrument_key, as_of, category, basis, amount, unit, share, printed_total, page, reading)
                           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", (l["run_id"], l["key"], l["as_of"], l["category"], l["basis"], l["amount"], l["unit"], l["share"], l["total"], l["page"], l["reading"]))
        for m in imp:
            cur.execute("insert into gpf_impacts (run_id, instrument_key, project, indicator, value, unit, page, reading) values (%s,%s,%s,%s,%s,%s,%s,%s)",
                        (m["run_id"], m["key"], m["project"], m["indicator"], m["value"], m["unit"], m["page"], m["reading"]))
        con.commit()
    print(f"stored in gpf_* tables: {len(docs)} documents, {sum(len(d['cells']) for d in docs)} figure readings, {len(inst)} bond fields, {len(alloc)} allocation lines, {len(imp)} impacts")


if __name__ == "__main__":
    main()
