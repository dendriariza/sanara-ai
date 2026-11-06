"""Stage 4 — two-pass extraction with mechanical gates. Produces staging rows in `extractions`.

For every (doc, page, indicator) that triage confirmed:
  pass 1  "careful analyst": page text (+ previous/next page as context), indicator definition, rules, examples
  pass 2  "skeptical auditor": same inputs, prompt framed to look for reasons the obvious number is WRONG
          (wrong year column, wrong scope, parent vs group, intensity vs absolute)
Both return the same schema. Code then:
  - parses the number (Indonesian / English formats), applies multiplier words, normalises unit
  - verifies the quote exists verbatim on the page (gate_quote) — fails -> row kept but flagged
  - checks period and unit gates
  - pairs the two passes and sets agreement = agree | disagree

Nothing here writes to `observations`. That happens only on QC approval (qc_import.py).

  export DATABASE_URL=... ANTHROPIC_API_KEY=...
  python3 -I pipeline/extract.py --doc ADRO_SR_2024_xxxxxxxx [--fy 2024] [--skip-triage --run run_...]
"""
import argparse, json, os, re, sys, uuid
sys.path.insert(0, os.path.dirname(__file__))
from common import db, load_taxonomy, normalise, quote_on_page, period_matches, PROMPT_VERSION  # noqa: E402
from llm import structured_call, MODEL_EXTRACT  # noqa: E402
from triage import run_triage, new_run  # noqa: E402

SYSTEM_STATIC = """You extract sustainability disclosure data from Indonesian listed-company reports (Bahasa Indonesia or English).
You will be given ONE indicator definition and the text of one page (plus neighbouring pages for context only).

Hard rules
1. Only report a value that is printed on the TARGET page. Context pages are for understanding headers and units, never a source.
2. `quote` must be copied VERBATIM from the target page, including the number, in the original language. Do not translate, do not
   paraphrase, do not fix typos. 8–60 words. If you cannot find a verbatim sentence or table line, set disclosed=false.
3. `value_as_printed` is the number exactly as it appears (keep '1.234.567,8' style). Never compute, sum, convert or round.
4. `period_as_printed` is the column/row label the value belongs to (e.g. '2024', 'FY2023', 'Tahun 2024'). If several years are shown,
   pick the one matching the requested fiscal year; if that year is absent, set disclosed=false.
5. `unit_as_printed` and `multiplier_as_printed` are the unit and any scaling words as printed ('tCO2e', 'dalam juta Rupiah', 'ribu ton').
6. Follow the indicator's boundary_rule and period_rule exactly. Put boundary/scope caveats in `boundary_note`.
7. If the page discusses the topic but does not disclose the indicator's value for the company (policy text, targets, GRI index,
   table of contents, a different scope), set disclosed=false and explain in `why_not`.
8. confidence: 0.95+ only when label, year column, unit and value are all unambiguous.
9. Boolean indicators: always set `value_bool` (true/false) and put the supporting wording in `value_text`.
   Categorical indicators: `value_text` must be exactly one of the allowed values listed for the indicator."""

PASS2_FRAME = """SECOND-OPINION MODE. Another analyst has already extracted from this page. Your job is to find the reasons their most
obvious reading would be WRONG: the number under the wrong year column, a restated prior-year figure, a parent-only figure where
group is required, an intensity where an absolute is required, a target instead of an actual, a subtotal instead of a total, a
different scope or category. Extract independently with that scrutiny. If the obvious number survives, return it; if not, return the
correct one or disclosed=false."""

SCHEMA = {
    "type": "object",
    "properties": {
        "disclosed": {"type": "boolean"},
        "why_not": {"type": "string"},
        "value_as_printed": {"type": "string"},
        "value_text": {"type": "string", "description": "for text/categorical/boolean indicators: the category or statement"},
        "value_bool": {"type": "boolean"},
        "unit_as_printed": {"type": "string"},
        "multiplier_as_printed": {"type": "string"},
        "period_as_printed": {"type": "string"},
        "boundary_note": {"type": "string"},
        "quote": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["disclosed", "confidence"],
}


NEG_WORDS = re.compile(r"\b(no|not|none|tidak|belum|bukan|false|absent|without)\b", re.I)


def coerce_bool(text):
    """Boolean fallback when the model returned a statement instead of value_bool."""
    if text is None: return None
    t = str(text).strip().lower()
    if t in ("true", "yes", "ya", "1"): return True
    if t in ("false", "no", "tidak", "0"): return False
    return not bool(NEG_WORDS.search(t))


def already_extracted(cur, doc_id, page, indicator_id, taxonomy_version):
    cur.execute("""select 1 from extractions e join extraction_runs r using (run_id)
                   where e.doc_id=%s and e.page=%s and e.indicator_id=%s and r.taxonomy_version=%s
                     and r.prompt_version=%s limit 1""", (doc_id, page, indicator_id, taxonomy_version, PROMPT_VERSION))
    return cur.fetchone() is not None


def indicator_block(ind, examples):
    ex = "\n".join(f"  - {e}" for e in examples) if examples else "  (none yet)"
    return f"""INDICATOR {ind['indicator_id']} — {ind['label']} / {ind.get('label_id') or ''}
value_type: {ind['value_type']}   allowed units: {', '.join(ind.get('unit_allowed') or []) or 'n/a'}
definition: {ind['definition']}
boundary_rule: {ind.get('boundary_rule') or '-'}
period_rule: {ind.get('period_rule') or '-'}
scope: {ind.get('scope') or '-'}   allowed values: {ind.get('allowed_values') or '-'}
HOW TO SCORE / RECORD (follow exactly; it decides disclosed vs not): {ind.get('scoring_rule') or ind.get('extraction_notes') or '-'}
examples of good disclosures for this indicator:
{ex}"""


def load_examples(cur, indicator_id, limit=3):
    cur.execute("""select value_repr || ' — "' || quote || '"' from examples where indicator_id=%s and active order by added_at desc limit %s""",
                (indicator_id, limit))
    rows = [r[0] for r in cur.fetchall()]
    return rows


def get_page(cur, doc_id, page):
    cur.execute("select text from document_pages where doc_id=%s and page=%s", (doc_id, page))
    r = cur.fetchone(); return r[0] if r else ""


def extract_pair(cur, run_id, doc_id, ticker, fy, page, ind, examples):
    target = get_page(cur, doc_id, page)
    prev_, next_ = get_page(cur, doc_id, page - 1), get_page(cur, doc_id, page + 1)
    ctx = f"REQUESTED FISCAL YEAR: {fy}\nCOMPANY TICKER: {ticker}\n\n{indicator_block(ind, examples)}\n\n"
    body = (f"PREVIOUS PAGE {page-1} (context only):\n<<<\n{prev_[:3000]}\n>>>\n\n"
            f"TARGET PAGE {page}:\n<<<\n{target[:14000]}\n>>>\n\n"
            f"NEXT PAGE {page+1} (context only):\n<<<\n{next_[:3000]}\n>>>")
    pair_id = uuid.uuid4()
    results = []
    for pass_no, dyn in ((1, ""), (2, PASS2_FRAME)):
        res, usage = structured_call(MODEL_EXTRACT, SYSTEM_STATIC, dyn, ctx + body, "report_extraction", SCHEMA, max_tokens=3000)
        results.append((pass_no, res, usage))
    # gates + insert
    inserted = []
    for pass_no, res, usage in results:
        disclosed = bool(res.get("disclosed"))
        vnorm, unorm, gate_unit = (None, None, None)
        value_num = None
        if disclosed and ind["value_type"] == "numeric":
            vnorm, unorm, gate_unit = normalise(res.get("value_as_printed"), res.get("unit_as_printed"), res.get("multiplier_as_printed"), ind)
            value_num = vnorm
        if disclosed and ind["value_type"] == "boolean" and res.get("value_bool") is None:
            res["value_bool"] = coerce_bool(res.get("value_text") or res.get("value_as_printed"))
        gate_quote = quote_on_page(res.get("quote", ""), target) if disclosed else None
        gate_period = period_matches(res.get("period_as_printed", ""), fy) if disclosed else None
        if disclosed and ind["value_type"] == "categorical":
            allowed = [a.lower() for a in (ind.get("unit_allowed") or [])]
            gate_unit = (res.get("value_text") or "").strip().lower() in allowed if allowed else None
        cur.execute("""
          insert into extractions (run_id, doc_id, ticker, indicator_id, period_fy, page, pass_no, pair_id,
                                   value_num, value_text, value_bool, unit_as_printed, multiplier_as_printed, period_as_printed,
                                   boundary_note, quote, model_confidence, disclosed, raw_json,
                                   value_normalised, unit_normalised, gate_quote, gate_period, gate_unit)
          values (%s,%s,%s,%s,%s,%s,%s,%s, %s,%s,%s,%s,%s,%s, %s,%s,%s,%s,%s, %s,%s,%s,%s,%s) returning extraction_id
        """, (run_id, doc_id, ticker, ind["indicator_id"], fy, page, pass_no, str(pair_id),
              value_num, res.get("value_text"), res.get("value_bool"), res.get("unit_as_printed"), res.get("multiplier_as_printed"),
              res.get("period_as_printed"), res.get("boundary_note"), res.get("quote"), res.get("confidence"), disclosed,
              json.dumps(res), vnorm, unorm, gate_quote, gate_period, gate_unit))
        inserted.append((cur.fetchone()[0], disclosed, value_num, res.get("value_text"), res.get("value_bool")))
        cur.execute("update extraction_runs set input_tokens = input_tokens + %s, output_tokens = output_tokens + %s where run_id=%s",
                    (usage["input"] + usage["cache_read"] + usage["cache_write"], usage["output"], run_id))
    # agreement
    (_, d1, n1, t1, b1), (_, d2, n2, t2, b2) = inserted
    if d1 != d2: agr = "disagree"
    elif not d1: agr = "agree"
    elif ind["value_type"] == "numeric":
        agr = "agree" if (n1 is not None and n2 is not None and abs(n1 - n2) <= 1e-9 * max(1, abs(n1))) else "disagree"
    elif ind["value_type"] == "boolean": agr = "agree" if b1 == b2 else "disagree"
    else: agr = "agree" if (t1 or "").strip().lower() == (t2 or "").strip().lower() else "disagree"
    cur.execute("update extractions set agreement=%s where pair_id=%s", (agr, str(pair_id)))
    return agr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", action="append", required=True); ap.add_argument("--fy", type=int)
    ap.add_argument("--min-conf", type=float, default=0.5); ap.add_argument("--run", help="reuse an existing triage run")
    ap.add_argument("--skip-triage", action="store_true"); ap.add_argument("--limit", type=int, help="max pairs per doc (testing)")
    a = ap.parse_args()
    with db() as conn, conn.cursor() as cur:
        version, taxonomy = load_taxonomy(cur)
        tax = {i["indicator_id"]: i for i in taxonomy}
        run_id = a.run or new_run(cur, version, a.doc, "triage+extract")
        conn.commit()
        total = {"agree": 0, "disagree": 0}
        for doc_id in a.doc:
            cur.execute("select ticker, fiscal_year from documents where doc_id=%s", (doc_id,))
            r = cur.fetchone()
            if not r: sys.exit(f"unknown doc_id {doc_id}")
            ticker, fy = r[0], a.fy or r[1]
            if not a.skip_triage:
                n, sent, usage = run_triage(cur, run_id, doc_id, taxonomy, a.min_conf)
                conn.commit(); print(f"{doc_id}: triage {n} pages, {sent} model calls")
            cur.execute("""select page, indicator_id, confidence from page_triage
                           where run_id=%s and doc_id=%s and source='model' and confidence>=%s order by page""",
                        (run_id, doc_id, a.min_conf))
            pairs = cur.fetchall()
            if a.limit: pairs = pairs[:a.limit]
            print(f"{doc_id}: {len(pairs)} (page, indicator) pairs to extract with {MODEL_EXTRACT}")
            skipped = 0
            for page, iid, conf in pairs:
                ind = tax.get(iid)
                if not ind: continue
                if already_extracted(cur, doc_id, page, iid, version):
                    skipped += 1; continue
                agr = extract_pair(cur, run_id, doc_id, ticker, fy, page, ind, load_examples(cur, iid))
                total[agr] += 1
                conn.commit()
            if skipped: print(f"{doc_id}: skipped {skipped} pairs already extracted under taxonomy {version} / prompts {PROMPT_VERSION}")
            cur.execute("update extraction_runs set n_candidates = n_candidates + %s where run_id=%s", (len(pairs) - skipped, run_id))
            conn.commit()
        cur.execute("update extraction_runs set status='done', finished_at=now() where run_id=%s", (run_id,))
        conn.commit()
    print(f"run {run_id}: pairs agree={total['agree']} disagree={total['disagree']}  -> next: python3 -I pipeline/qc_export.py --run {run_id}")


if __name__ == "__main__":
    main()
