"""Stage 4 — per-page, two-pass extraction with mechanical gates. Produces staging rows in `extractions`.

v1 (p1.0): ONE model call per page per pass. The page is sent once with every datapoint triage confirmed on it, and the
model returns one result per datapoint. Pages run in parallel (EXTRACT_WORKERS, default 8). A per-run budget
(--budget USD) stops the run cleanly; what was extracted stays in staging and the run is marked budget_hit.

For every confirmed page:
  pass 1  "careful analyst": page text (+ previous/next page as context), datapoint definitions and scoring rules
  pass 2  "skeptical auditor": same inputs, framed to look for reasons the obvious reading is WRONG
Then code, per datapoint:
  - parses the number (Indonesian / English formats), applies multiplier words, normalises unit
  - verifies the quote exists verbatim on the page (gate_quote)
  - checks period and unit gates
  - pairs the two passes and sets agreement = agree | disagree
Nothing here writes to `observations`. That happens only on QC approval (qc_import.py).

  export DATABASE_URL=... ANTHROPIC_API_KEY=...
  python3 -I pipeline/extract.py --doc BBRI_SR_2025_xxxxxxxx [--budget 25] [--limit N] [--skip-triage --run run_...]
"""
import argparse, base64, json, os, re, sys, uuid, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(__file__))
from common import (db, load_taxonomy, normalise, number_in_quote, quote_on_page, period_matches, PROMPT_VERSION, DOC_LEVEL,  # noqa: E402
                    calc_mode, calc_value, canon_of, CALC_NOTES, quote_lines_on_page, stated_all, stated_zero)
from llm import structured_call, MODEL_EXTRACT, usage_cost, add_cost, collecting, prefetch, BATCH  # noqa: E402
from triage import run_triage, new_run  # noqa: E402
from layout import year_of_value  # noqa: E402

WORKERS = int(os.environ.get("EXTRACT_WORKERS") or 8)
BATCH_PAGES = int(os.environ.get("BATCH_PAGES") or 60)   # pages per batch; the budget is checked between batches

SYSTEM_STATIC = """You extract disclosure data from Indonesian listed-company sustainability and annual reports (Bahasa Indonesia or English).
You are given the text of ONE target page (plus neighbouring pages for context only) and a list of DATAPOINTS that may be
disclosed on it. Return one result per datapoint, in the same order, each with the datapoint's id.

Hard rules
1. Only report a value that is printed on the TARGET page. Context pages are for understanding headers and units, never a source.
2. `quote` must be copied VERBATIM from the target page, including the number, in the original language. Do not translate, do not
   paraphrase, do not fix typos. 8–60 words (a table line may be shorter). If you cannot find a verbatim sentence or table
   line, set disclosed=false. Table text is often flattened: copy one continuous run of characters exactly as it appears in
   the page text you were given, in that order, without re-ordering cells or inserting labels from elsewhere.
3. `value_as_printed` is the number exactly as it appears (keep '1.234.567,8' style). Never compute, sum, convert or round.
   CALCULATED VALUES. Only where the datapoint says CALCULATION ALLOWED, and only when the value itself is not printed but its
   inputs are printed together in ONE table or ONE sentence on the target page: leave `value_as_printed` empty and give the
   inputs exactly as printed in `calc_numerator` (the numbers that add up to the top) and `calc_denominator` (the numbers that
   add up to the bottom; leave it empty for a plain sum). The arithmetic is done by code, not by you. Every input must be inside
   `quote` and must come from the requested year's column. For a share of a total, when the table prints the parts (for example
   men and women), list the parts in `calc_denominator` instead of the total, so the total can be checked. Say in
   `boundary_note` what was added up (which rows, levels or categories). If the percentage or total itself is printed, report it
   as printed and give no calculation inputs.
4. `period_as_printed` is the column/row label the value belongs to (e.g. '2025', 'FY2025', 'Tahun 2025'). If several years are shown,
   pick the one matching the requested reporting year; if that year is absent, set disclosed=false.
5. `unit_as_printed` and `multiplier_as_printed` are the unit and any scaling words as printed ('orang', 'dalam juta Rupiah', '%').
6. Follow each datapoint's HOW TO SCORE / RECORD rule exactly. It decides what counts as disclosed. Scope caveats go in `boundary_note`.
7. If the page discusses the topic but does not disclose the datapoint for the company (policy text, targets, GRI index, table of
   contents, a different scope), set disclosed=false and explain in `why_not`. A datapoint not on this page is disclosed=false.
8. confidence: 0.95+ only when label, year column, unit and value are all unambiguous.
   TABLE VIEW. For pages with tables you also get a TABLE VIEW of the same target page: its words kept in place, so each row
   is one line and each header sits above its column. Read tables from the TABLE VIEW, find the column under the requested
   year's header, and copy `quote` as ONE line of the TABLE VIEW exactly as it appears (the row that holds the value). When
   the figures you need sit on different rows (inputs of a calculation), put each row on its own line of `quote`. Read
   sentences from the normal page text.
9. Y/N datapoints: always set `value_bool` and put the supporting wording in `value_text`.
   Category datapoints: `value_text` must be exactly one of the allowed values listed for the datapoint.
   Text datapoints (lists): `value_text` is the semicolon-separated list as the rule asks, items as written on the page."""

IMAGE_FRAME = """You are given an IMAGE of the target page instead of its text. Read every value from the image itself: find the
row and the column under the requested year's header by looking at the table. `quote` is the row or sentence as you read it in
the image, numbers exactly as printed. Everything else in the rules applies unchanged.

"""

FAMILY = ["G10", "J01", "J02", "I01", "I02"]      # workforce datapoints printed in the same tables: asked together

PASS2_FRAME = """SECOND-OPINION MODE. Another analyst has already extracted from this page. Your job is to find the reasons their most
obvious reading would be WRONG: the number under the wrong year column, a restated prior-year figure, a parent-only figure where
group is required, a percentage where a count is required (or the reverse), a target instead of an actual, a subtotal instead of a
total, a different scope or category, a datapoint the HOW TO SCORE rule says does not count. Extract independently with that
scrutiny. If the obvious reading survives, return it; if not, return the correct one or disclosed=false."""

ITEM = {
    "type": "object",
    "properties": {
        "indicator_id": {"type": "string"},
        "disclosed": {"type": "boolean"},
        "why_not": {"type": "string"},
        "value_as_printed": {"type": "string"},
        "value_text": {"type": "string"},
        "value_bool": {"type": "boolean"},
        "unit_as_printed": {"type": "string"},
        "multiplier_as_printed": {"type": "string"},
        "period_as_printed": {"type": "string"},
        "boundary_note": {"type": "string"},
        "quote": {"type": "string"},
        "calc_numerator": {"type": "array", "items": {"type": "string"}},
        "calc_denominator": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["indicator_id", "disclosed", "confidence"],
}
SCHEMA = {"type": "object", "properties": {"results": {"type": "array", "items": ITEM}}, "required": ["results"]}

NEG_WORDS = re.compile(r"\b(no|not|none|tidak|belum|bukan|false|absent|without)\b", re.I)


def coerce_bool(text):
    if text is None: return None
    t = str(text).strip().lower()
    if t in ("true", "yes", "ya", "y", "1"): return True
    if t in ("false", "no", "tidak", "n", "0"): return False
    return not bool(NEG_WORDS.search(t))


CALC_TEXT = {"share": "CALCULATION ALLOWED: share = numerator ÷ denominator × 100, from counts printed in one table",
             "sum": "CALCULATION ALLOWED: sum of the parts printed on one table row or in one sentence (e.g. men + women)",
             None: "CALCULATION: not allowed, record only a printed value"}


def datapoint_block(ind, examples):
    ex = "\n".join(f"    - {e}" for e in examples) if examples else "    (none yet)"
    calc = CALC_TEXT[calc_mode(ind)] + (". " + CALC_NOTES[ind["indicator_id"]] if ind["indicator_id"] in CALC_NOTES else "")
    return f"""DATAPOINT {ind['indicator_id']} — {ind['label']}
  type: {ind['value_type']}   unit: {', '.join(ind.get('unit_allowed') or []) or 'n/a'}   allowed values: {ind.get('allowed_values') or '-'}
  scope: {ind.get('scope') or '-'}
  definition: {ind['definition']}
  HOW TO SCORE / RECORD: {ind.get('scoring_rule') or ind.get('extraction_notes') or '-'}
  {calc}
  examples of accepted disclosures:
{ex}"""


def load_examples(cur, indicator_id, limit=2):
    cur.execute("""select value_repr || ' — "' || quote || '"' from examples where indicator_id=%s and active order by added_at desc limit %s""",
                (indicator_id, limit))
    return [r[0] for r in cur.fetchall()]


def already_extracted(cur, doc_id, page, taxonomy_version):
    cur.execute("""select distinct e.indicator_id from extractions e join extraction_runs r using (run_id)
                   where e.doc_id=%s and e.page=%s and r.taxonomy_version=%s and r.prompt_version=%s""",
                (doc_id, page, taxonomy_version, PROMPT_VERSION))
    return {r[0] for r in cur.fetchall()}


def call_page(job):
    """Runs in a worker thread: both passes for one page. No DB access here."""
    ticker, fy, page, target, prev_, next_, inds, examples = job[:8]
    layout, render = (job[8], job[9]) if len(job) > 9 else (None, None)
    blocks = "\n\n".join(datapoint_block(i, examples.get(i["indicator_id"], [])) for i in inds)
    ctx = f"REQUESTED REPORTING YEAR: {fy}\nCOMPANY TICKER: {ticker}\n\nDATAPOINTS TO LOOK FOR ON THE TARGET PAGE ({len(inds)}):\n\n{blocks}\n\n"
    view = f"\n\nTABLE VIEW OF TARGET PAGE {page} (same page, words kept in place):\n<<<\n{layout[:18000]}\n>>>" if layout else ""
    body = (f"PREVIOUS PAGE {page-1} (context only):\n<<<\n{prev_[:2500]}\n>>>\n\n"
            f"TARGET PAGE {page}:\n<<<\n{target[:14000]}\n>>>{view}\n\n"
            f"NEXT PAGE {page+1} (context only):\n<<<\n{next_[:2500]}\n>>>")
    out = []
    max_tokens = 1200 + 500 * len(inds)
    res, usage = structured_call(MODEL_EXTRACT, SYSTEM_STATIC, "", ctx + body, "page_extraction", SCHEMA, max_tokens=max_tokens)
    out.append((1, res.get("results") or [], usage, "text"))
    # second pass: an independent reading of the page image when the PDF is available, otherwise the same text
    img = None
    if render is not None:
        try: img = render(page)
        except Exception as e: print(f"  page {page}: image not rendered ({type(e).__name__}: {e}); second pass reads the text", file=sys.stderr, flush=True)
    if img:
        content = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(img).decode()}},
                   {"type": "text", "text": ctx + f"The image above is TARGET PAGE {page}."}]
        res, usage = structured_call(MODEL_EXTRACT, SYSTEM_STATIC, IMAGE_FRAME + PASS2_FRAME, content, "page_extraction", SCHEMA, max_tokens=max_tokens)
        out.append((2, res.get("results") or [], usage, "image"))
    else:
        res, usage = structured_call(MODEL_EXTRACT, SYSTEM_STATIC, PASS2_FRAME, ctx + body, "page_extraction", SCHEMA, max_tokens=max_tokens)
        out.append((2, res.get("results") or [], usage, "text"))
    return page, out


def figures_on_page(res, page_text: str) -> bool:
    """Image pass: every figure the model read (the value, or each calculation input) is a whole number somewhere in the page text."""
    vals = [res.get("value_as_printed")] if (res.get("value_as_printed") or "").strip() else []
    vals += list(res.get("calc_numerator") or []) + list(res.get("calc_denominator") or [])
    return bool(vals) and all(number_in_quote(str(v), page_text) for v in vals)


def year_by_position(res, layout, fy):
    """(True, how) when the table view places the value (or every calculation input) under the requested year;
    (False, how) only when a firm position says another year; (None, how) when the table view cannot say."""
    if not layout: return None, None
    vals = list(res.get("calc_numerator") or []) + list(res.get("calc_denominator") or []) if res.get("calc") else [res.get("value_as_printed")]
    seen, firm, how = set(), True, None
    for v in vals:
        y, h, strong = year_of_value(layout, v, res.get("quote") or "")
        if y is None: return None, h
        seen.add(y); firm = firm and strong; how = h
    if seen == {fy}: return True, f"{how}: {fy}"
    if firm: return False, f"{how}: {', '.join(str(y) for y in sorted(seen))}"
    return None, f"position unclear ({how}: {', '.join(str(y) for y in sorted(seen))})"


def page_renderer(cur, doc_id, long_side=1568):
    """-> render(page) giving a JPEG of the PDF page, or None when the PDF cannot be fetched. Rendering is serialised (PyMuPDF)."""
    cur.execute("select storage_path from documents where doc_id=%s", (doc_id,))
    r = cur.fetchone()
    if not r or not r[0] or not (os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SECRET_KEY")): return None
    try:
        import pymupdf as fitz
        from supabase import create_client
        data = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"]).storage.from_("source-docs").download(r[0])
        pdf = fitz.open(stream=data, filetype="pdf")
    except Exception as e:
        print(f"{doc_id}: PDF not available for images ({type(e).__name__}: {e})", file=sys.stderr, flush=True); return None
    lock = threading.Lock()
    def render(page_no):
        with lock:
            pg = pdf[page_no - 1]
            z = long_side / max(pg.rect.width, pg.rect.height, 1)
            return pg.get_pixmap(matrix=fitz.Matrix(z, z), alpha=False).tobytes("jpeg", jpg_quality=88)
    return render


def gate_and_insert(cur, run_id, doc_id, ticker, fy, page, target, inds, passes, layout=None):
    """Main thread: apply gates and write one pair per datapoint. `target` is the raw page text, `layout` its table view."""
    by_id = {i["indicator_id"]: i for i in inds}
    per_ind = {iid: {} for iid in by_id}
    mode_of = {p[0]: (p[3] if len(p) > 3 else "text") for p in passes}
    for pass_no, results, usage, *_ in passes:
        seen = set()
        for res in results:
            iid = (res.get("indicator_id") or "").strip()
            if iid not in by_id or iid in seen: continue
            seen.add(iid); per_ind[iid][pass_no] = res
        for iid in by_id:                      # datapoint omitted by the model = not disclosed on this page
            per_ind[iid].setdefault(pass_no, {"disclosed": False, "confidence": 0.3, "why_not": "not returned by model"})
    agreements = {}
    for iid, ind in by_id.items():
        pair_id = str(uuid.uuid4()); inserted = []
        for pass_no in (1, 2):
            res = per_ind[iid][pass_no]
            disclosed = bool(res.get("disclosed"))
            vnorm, unorm, gate_unit, value_num = None, None, None, None
            calc = None
            if disclosed and ind["value_type"] == "numeric":
                printed_ok = number_in_quote(res.get("value_as_printed"), res.get("quote"))
                calc = None if printed_ok else calc_value(res, ind)     # a printed figure always wins over a calculation
                if calc is not None and calc["value"] is not None:
                    # calculated from printed inputs: the code's arithmetic is the value, in the datapoint's own unit
                    vnorm = float(calc["value"]); unorm = canon_of(((ind.get("unit_allowed") or [""])[0]) or "")[0]; gate_unit = None
                    note = f"Calculated: {calc['expr']}." + ("" if calc["ok"] else f" [{calc['why']}]")
                    res["boundary_note"] = (note + " " + (res.get("boundary_note") or "")).strip()
                    res["calc"] = {k: calc[k] for k in ("value", "expr", "ok", "why", "num_total", "den_total")}
                else:
                    if calc is not None: res["why_not"] = (res.get("why_not") or "") + f" [{calc['why']}]"
                    calc = None
                    vnorm, unorm, gate_unit = normalise(res.get("value_as_printed"), res.get("unit_as_printed"), res.get("multiplier_as_printed"), ind)
                if vnorm is None and calc is None:
                    w = stated_zero(ind, res)             # "zero", "tidak ada", or a plain statement of none where zero is accepted
                    if w is not None:
                        res["value_as_printed"] = f"{w:g}"
                        vnorm, unorm, gate_unit = normalise(res["value_as_printed"], res.get("unit_as_printed"), res.get("multiplier_as_printed"), ind)
                value_num = vnorm
                if vnorm is None: disclosed = False; res["why_not"] = (res.get("why_not") or "") + " [no parseable number]"
            if disclosed and ind["value_type"] == "boolean" and res.get("value_bool") is None:
                res["value_bool"] = coerce_bool(res.get("value_text") or res.get("value_as_printed"))
            image_pass = mode_of.get(pass_no) == "image"
            gate_quote = quote_lines_on_page(res.get("quote", ""), target, layout or "") if disclosed else None
            if disclosed and image_pass:
                # read from the picture: the wording is a transcription, so the check is that every figure is on the page as text
                has_text = len((target or "").strip()) >= 40
                if ind["value_type"] == "numeric":
                    # a calculation read from the image must be allowed and valid; its inputs are checked against the page, not the wording
                    ok_calc = calc is None or calc["ok"] or calc["why"].startswith("calculation input not in quote")
                    gate_quote = ((figures_on_page(res, target) or stated_all(ind, res.get("value_as_printed"), res.get("quote"))) and ok_calc) if has_text else None
                else:
                    gate_quote = True if gate_quote else None
                res["quote_check"] = "figures on page" if has_text else "image only"
            elif disclosed and calc is not None:
                gate_quote = bool(gate_quote and calc["ok"])       # every input in the quote, quote on the page, calculation allowed
            elif disclosed and gate_quote and ind["value_type"] == "numeric" and not number_in_quote(res.get("value_as_printed"), res.get("quote")):
                if stated_all(ind, res.get("value_as_printed"), res.get("quote")): res["stated_all"] = True
                else: gate_quote = False; res["why_not"] = (res.get("why_not") or "") + " [figure not in quote]"
            per = (res.get("period_as_printed") or "").strip()
            # numeric values must sit under the right year column; an undated Y/N or text statement has no year to check
            gate_period = (period_matches(per, fy) if (per or ind["value_type"] == "numeric") else None) if disclosed else None
            if disclosed and ind["value_type"] == "numeric":
                pos, how = year_by_position(res, layout, fy)        # position on the table view overrides the model's own label
                if pos is not None: gate_period = pos; res["year_check"] = how
                else: res["year_check"] = f"model label ({how})" if how else "model label"
            if disclosed and ind["value_type"] == "categorical":
                allowed = [a.lower() for a in (ind.get("unit_allowed") or [])]
                gate_unit = (res.get("value_text") or "").strip().lower() in allowed if allowed else None
            cur.execute("""
              insert into extractions (run_id, doc_id, ticker, indicator_id, period_fy, page, pass_no, pair_id,
                                       value_num, value_text, value_bool, unit_as_printed, multiplier_as_printed, period_as_printed,
                                       boundary_note, quote, model_confidence, disclosed, raw_json,
                                       value_normalised, unit_normalised, gate_quote, gate_period, gate_unit, source_kind)
              values (%s,%s,%s,%s,%s,%s,%s,%s, %s,%s,%s,%s,%s,%s, %s,%s,%s,%s,%s, %s,%s,%s,%s,%s,'page')""",
                        (run_id, doc_id, ticker, iid, fy, page, pass_no, pair_id,
                         value_num, res.get("value_text"), res.get("value_bool"), res.get("unit_as_printed"), res.get("multiplier_as_printed"),
                         res.get("period_as_printed"), res.get("boundary_note"), res.get("quote"), res.get("confidence"), disclosed,
                         json.dumps(res), vnorm, unorm, gate_quote, gate_period, gate_unit))
            inserted.append((disclosed, value_num, res.get("value_text"), res.get("value_bool")))
        (d1, n1, t1, b1), (d2, n2, t2, b2) = inserted
        if d1 != d2: agr = "disagree"
        elif not d1: agr = "agree"
        elif ind["value_type"] == "numeric":
            agr = "agree" if (n1 is not None and n2 is not None and abs(n1 - n2) <= 1e-9 * max(1, abs(n1))) else "disagree"
        elif ind["value_type"] == "boolean": agr = "agree" if b1 == b2 else "disagree"
        else: agr = "agree" if (t1 or "").strip().lower() == (t2 or "").strip().lower() else "disagree"
        cur.execute("update extractions set agreement=%s where pair_id=%s", (agr, pair_id))
        agreements[iid] = (agr, d1 or d2)
    return agreements


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", action="append", required=True); ap.add_argument("--fy", type=int)
    ap.add_argument("--min-conf", type=float, default=0.5); ap.add_argument("--run", help="reuse an existing triage run")
    ap.add_argument("--skip-triage", action="store_true"); ap.add_argument("--limit", type=int, help="max pages per doc (testing)")
    ap.add_argument("--budget", type=float, default=float(os.environ.get("RUN_BUDGET_USD") or 25), help="stop when estimated spend reaches this (USD)")
    ap.add_argument("--no-images", action="store_true", help="second pass reads the text again instead of the page image")
    ap.add_argument("--no-family", action="store_true", help="do not ask workforce datapoints together")
    ap.add_argument("--only", help="comma-separated datapoint ids: look only for these (a targeted re-run after a keyword fix)")
    ap.add_argument("--fallback-pages", type=int, default=3, help="datapoints the triage model confirmed nowhere: send their top-N keyword pages anyway")
    a = ap.parse_args()
    with db() as conn, conn.cursor() as cur:
        version, taxonomy = load_taxonomy(cur)
        tax = {i["indicator_id"]: i for i in taxonomy if i["indicator_id"] not in DOC_LEVEL}
        run_id = a.run or new_run(cur, version, a.doc, "triage+extract v1")
        cur.execute("update extraction_runs set budget_usd=%s where run_id=%s", (a.budget, run_id))
        conn.commit()
        examples = {iid: load_examples(cur, iid) for iid in tax}
        totals = {"agree": 0, "disagree": 0, "disclosed": 0, "pages": 0}
        spent = lambda: (cur.execute("select coalesce(cost_usd_est,0) from extraction_runs where run_id=%s", (run_id,)), cur.fetchone()[0])[1]
        budget_hit = False
        for doc_id in a.doc:
            cur.execute("select ticker, fiscal_year, source_tier from documents where doc_id=%s", (doc_id,))
            r = cur.fetchone()
            if not r: sys.exit(f"unknown doc_id {doc_id}")
            ticker, fy, tier = r[0], a.fy or r[1], r[2]
            doc_tax = taxonomy
            if a.only:
                keep = {x.strip() for x in a.only.split(",") if x.strip()}
                doc_tax = [i for i in taxonomy if i["indicator_id"] in keep]
                if not doc_tax: sys.exit(f"--only {a.only}: no such datapoint")
                print(f"{doc_id}: looking only for {', '.join(i['indicator_id'] for i in doc_tax)}", flush=True)
            if tier == 2:
                # Tier 2 (official website) only fills gaps: datapoints with no current value for this issuer/year
                cur.execute("""select indicator_id from observations where ticker=%s and period_fy=%s and superseded_by is null and is_sample=false
                                 and disclosure_status not in ('not_disclosed','not_applicable')
                               union select indicator_id from extractions where ticker=%s and period_fy=%s and qc_primary and qc_status='pending'
                                 and source_kind='page'""", (ticker, fy, ticker, fy))
                have = {x[0] for x in cur.fetchall()}
                doc_tax = [i for i in doc_tax if i["indicator_id"] not in have]
                print(f"{doc_id}: Tier 2 website — looking only for {len(doc_tax)} datapoints with no value yet: {', '.join(i['indicator_id'] for i in doc_tax)}", flush=True)
            if not a.skip_triage:
                n, sent, usage = run_triage(cur, run_id, doc_id, doc_tax, a.min_conf)
                conn.commit(); print(f"{doc_id}: triage {n} pages, {sent} sent to the triage model, est. ${spent():.2f} so far", flush=True)
            if a.fallback_pages:
                cur.execute("""with confirmed as (select distinct indicator_id from page_triage where run_id=%s and doc_id=%s and source='model' and confidence>=%s),
                                    ranked as (select page, indicator_id, row_number() over (partition by indicator_id order by confidence desc, page desc) rn
                                               from page_triage where run_id=%s and doc_id=%s and source='keyword'
                                                 and indicator_id not in (select indicator_id from confirmed))
                               update page_triage p set source='fallback', confidence=%s
                                 from ranked r where p.run_id=%s and p.doc_id=%s and p.page=r.page and p.indicator_id=r.indicator_id and r.rn<=%s""",
                            (run_id, doc_id, a.min_conf, run_id, doc_id, a.min_conf, run_id, doc_id, a.fallback_pages))
                print(f"{doc_id}: fallback — {cur.rowcount} (page, datapoint) pairs added for datapoints the triage model confirmed nowhere", flush=True)
            if not a.no_family:
                # workforce datapoints sit in the same tables, which rarely carry each datapoint's keywords: ask for all of them together
                cur.execute("""insert into page_triage (run_id, doc_id, page, indicator_id, source, confidence)
                               select distinct p.run_id, p.doc_id, p.page, f.iid, 'fallback', %s
                               from page_triage p cross join unnest(%s::text[]) as f(iid)
                               where p.run_id=%s and p.doc_id=%s and p.source in ('model','fallback') and p.confidence>=%s and p.indicator_id = any(%s)
                               on conflict (run_id, doc_id, page, indicator_id) do update set source='fallback', confidence=excluded.confidence
                                 where page_triage.source='keyword'""",
                            (a.min_conf, [i for i in FAMILY if i in {x["indicator_id"] for x in doc_tax}], run_id, doc_id, a.min_conf, FAMILY))
                print(f"{doc_id}: workforce datapoints asked together on {cur.rowcount} more (page, datapoint) pairs", flush=True)
            cur.execute("""select page, array_agg(indicator_id order by indicator_id) from page_triage
                           where run_id=%s and doc_id=%s and source in ('model','fallback') and confidence>=%s group by page order by page""",
                        (run_id, doc_id, a.min_conf))
            page_sets = cur.fetchall()
            if a.limit: page_sets = page_sets[:a.limit]
            cur.execute("select page, coalesce(text_clean, text), text, text_layout from document_pages where doc_id=%s", (doc_id,))
            _pt = cur.fetchall(); text = {p: c for p, c, _, _ in _pt}; raw_text = {p: r for p, _, r, _ in _pt}   # model reads clean, quotes are checked against raw
            layouts = {p: l for p, _, _, l in _pt if l}
            render = None if a.no_images else page_renderer(cur, doc_id)
            print(f"{doc_id}: table view on {len(layouts)} pages; second pass reads {'the page image' if render else 'the text (no image)'}", flush=True)
            jobs = []
            for page, iids in page_sets:
                done = already_extracted(cur, doc_id, page, version)
                allowed_ids = {i["indicator_id"] for i in doc_tax}
                inds = [tax[i] for i in iids if i in tax and i in allowed_ids and i not in done]
                if not inds: continue
                jobs.append((ticker, fy, page, text.get(page, ""), text.get(page - 1, ""), text.get(page + 1, ""), inds, examples, layouts.get(page), render))
            n_pairs = sum(len(j[6]) for j in jobs)
            print(f"{doc_id}: {len(jobs)} pages / {n_pairs} (page, datapoint) pairs to extract with {MODEL_EXTRACT}, {WORKERS} workers, budget ${a.budget}", flush=True)
            cur.execute("update extraction_runs set n_candidates = n_candidates + %s where run_id=%s", (n_pairs, run_id)); conn.commit()
            chunks = [jobs[i:i + BATCH_PAGES] for i in range(0, len(jobs), BATCH_PAGES)] if BATCH else [jobs]
            for ci, chunk in enumerate(chunks):
              if budget_hit: break
              if BATCH:
                  with collecting() as reqs:
                      for j in chunk:
                          try: call_page(j)
                          except Exception as e: print(f"  page {j[2]}: not prepared ({type(e).__name__}: {e})", file=sys.stderr, flush=True)
                  prefetch(reqs, f"extract {doc_id} part {ci + 1}/{len(chunks)}")
              with ThreadPoolExecutor(max_workers=WORKERS) as ex:
                  pending = {}
                  it = iter(chunk)
                  def submit_next():
                      j = next(it, None)
                      if j is not None: pending[ex.submit(call_page, j)] = j
                  for _ in range(WORKERS): submit_next()
                  while pending:
                      fut = next(as_completed(list(pending)))
                      job = pending.pop(fut)
                      try:
                          page, passes = fut.result()
                      except Exception as e:
                          print(f"  page {job[2]}: FAILED {type(e).__name__}: {e}", file=sys.stderr, flush=True)
                          if "credit balance" in str(e).lower(): budget_hit = True
                          else: submit_next()
                          continue
                      agrs = gate_and_insert(cur, run_id, doc_id, ticker, fy, page, raw_text.get(page) or job[3], job[6], passes, layouts.get(page))
                      for pass_no, _, usage, *_ in passes:
                          cur.execute("update extraction_runs set input_tokens = input_tokens + %s, output_tokens = output_tokens + %s, n_calls = n_calls + 1 where run_id=%s",
                                      (usage["input"] + usage["cache_read"] + usage["cache_write"], usage["output"], run_id))
                          add_cost(cur, run_id, MODEL_EXTRACT, usage)
                      cur.execute("update extraction_runs set n_pages_extracted = n_pages_extracted + 1 where run_id=%s", (run_id,))
                      conn.commit()
                      totals["pages"] += 1
                      for agr, disc in agrs.values():
                          totals[agr] += 1; totals["disclosed"] += int(bool(disc))
                      s = spent()
                      print(f"  page {page}: {len(job[6])} datapoints, {sum(1 for _, d in agrs.values() if d)} disclosed · run est. ${s:.2f}", flush=True)
                      if s >= a.budget and not budget_hit:
                          budget_hit = True
                          print(f"BUDGET ${a.budget} reached — finishing in-flight pages, not starting new ones", flush=True)
                      if not budget_hit: submit_next()
            cur.execute("update extraction_runs set budget_hit=%s where run_id=%s", (budget_hit, run_id)); conn.commit()
            if budget_hit: break
        cur.execute("update extraction_runs set status='done', finished_at=now() where run_id=%s", (run_id,))
        conn.commit()
        cur.execute("select n_pages_scanned, n_pages_sent, n_pages_skipped, n_calls, input_tokens, output_tokens, cost_usd_est from extraction_runs where run_id=%s", (run_id,))
        st = cur.fetchone()
    print(f"run {run_id}: pages scanned {st[0]}, skipped (toc/index/glossary) {st[2]}, triaged {st[1]}, extracted {totals['pages']}; "
          f"pairs agree={totals['agree']} disagree={totals['disagree']} disclosed={totals['disclosed']}; "
          f"calls {st[3]}, tokens in {st[4]:,} out {st[5]:,}, est. cost ${st[6] or 0:.2f}{' (BUDGET HIT)' if budget_hit else ''}")


if __name__ == "__main__":
    main()
