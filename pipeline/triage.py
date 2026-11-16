"""Stage 3 — page triage. Decides which (page, indicator) pairs are worth a strong-model extraction call.

  1. Keyword pre-filter (free): a page is a candidate for an indicator if any keywords_id/keywords_en hit,
     unless a negative keyword hits and fewer than 2 positive keywords do.
  2. Cheap-model confirmation: for each candidate page, one call listing the candidate indicators
     (label + one-line definition) -> which are actually disclosed on this page, with confidence.
     Pages with no keyword candidates are never sent.

Writes page_triage rows (source='keyword' for prefilter hits, 'model' for confirmed) under a run_id
created by extract.py (or this script when run standalone).

  export DATABASE_URL=... ANTHROPIC_API_KEY=...
  python3 -I pipeline/triage.py --doc ADRO_SR_2024_xxxxxxxx [--doc ...] [--min-conf 0.5]
"""
import argparse, json, os, re, sys, uuid, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
from common import db, load_taxonomy, keyword_hits, page_kind, DOC_LEVEL, PROMPT_VERSION  # noqa: E402
from llm import structured_call, prefetch, MODEL_TRIAGE, add_cost  # noqa: E402

TRIAGE_SYSTEM = """You are a page classifier for Indonesian corporate sustainability and annual reports (Bahasa Indonesia and English).
You are given the text of ONE page and a list of candidate indicators. Your only job: for each candidate, say whether this page
DISCLOSES A VALUE OR A CLEAR STATEMENT for that indicator for the reporting company.

Rules
- "Discloses" means a number with a unit, a yes/no fact, or a named item (e.g. an assurance provider) is on THIS page. A heading,
  a policy sentence, a table-of-contents line or a GRI index entry does not count.
- Be strict on indicator identity: Scope 1 is not Scope 2; employee LTIFR is not contractor LTIFR; a target is not an actual.
- A page can disclose several indicators. If none are disclosed, return an empty list.
- Confidence 0.9+ only when the value and its label are unambiguous on the page."""

TRIAGE_SCHEMA = {
    "type": "object",
    "properties": {
        "disclosed": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "indicator_id": {"type": "string"},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    "why": {"type": "string", "description": "<=15 words: what on the page shows it"},
                },
                "required": ["indicator_id", "confidence"],
            },
        }
    },
    "required": ["disclosed"],
}


def keyword_weight(k: str) -> float:
    """Specific terms (acronyms, units, multi-word phrases, codes) count fully; bare years and single
    common words count partially, so a page needs real evidence to be sent to the model."""
    k = k.strip()
    if re.fullmatch(r"(19|20)\d\d", k): return 0.25                     # 2030, 2050
    if " " in k or "-" in k: return 1.0                                  # multi-word phrase
    if re.search(r"[A-Z]{2,}|\d", k): return 1.0                         # LTIFR, tCO2e, ISAE 3000, B3
    if len(k) <= 4: return 0.25                                          # ha, GJ handled above; short words
    return 0.5                                                           # single common word


def candidates_for_page(text, taxonomy, threshold=1.0):
    out = []
    for ind in taxonomy:
        pos, neg = keyword_hits(text, ind)
        if not pos: continue
        score = sum(keyword_weight(k) for k in pos)
        if neg and score < 2.0: continue
        if score >= threshold:
            out.append((ind, pos))
    return out


def triage_prompt(page, text, cands):
    listing = "\n".join(f"- {i['indicator_id']}: {i['label']} — {i['definition']}" for i, _ in cands)
    return f"CANDIDATE INDICATORS:\n{listing}\n\nPAGE {page} TEXT:\n<<<\n{text[:12000]}\n>>>"


def run_triage(cur, run_id, doc_id, taxonomy, min_conf=0.5, dry=False):
    cur.execute("select page, coalesce(text_clean, text), char_count, page_kind from document_pages where doc_id=%s order by page", (doc_id,))
    pages = cur.fetchall()
    if not pages: sys.exit(f"{doc_id}: no document_pages — run ingest.py first")
    taxonomy = [i for i in taxonomy if i["indicator_id"] not in DOC_LEVEL]    # document-level datapoints are not on a page
    sent, skipped, usage_tot = 0, 0, {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}
    if not dry:   # one batch for the whole document; the loop below then reads the answers
        reqs = []
        for page, text, cc, kind in pages:
            if (kind or page_kind(text)) != "body": continue
            cands = candidates_for_page(text, taxonomy)
            if cands: reqs.append((MODEL_TRIAGE, TRIAGE_SYSTEM, "", triage_prompt(page, text, cands), "classify_page", TRIAGE_SCHEMA, 2500))
        prefetch(reqs, f"triage {doc_id}")
    for page, text, cc, kind in pages:
        if kind is None:
            kind = page_kind(text)
            cur.execute("update document_pages set page_kind=%s where doc_id=%s and page=%s", (kind, doc_id, page))
        if kind != "body":
            skipped += 1; continue
        cands = candidates_for_page(text, taxonomy)
        if not cands: continue
        for ind, pos in cands:
            cur.execute("""insert into page_triage (run_id, doc_id, page, indicator_id, source, confidence)
                           values (%s,%s,%s,%s,'keyword',%s) on conflict do nothing""",
                        (run_id, doc_id, page, ind["indicator_id"], min(1.0, 0.3 + 0.1 * len(pos))))
        if dry: continue
        result, usage = structured_call(MODEL_TRIAGE, TRIAGE_SYSTEM, "", triage_prompt(page, text, cands), "classify_page", TRIAGE_SCHEMA, max_tokens=2500)
        sent += 1
        for k in usage_tot: usage_tot[k] += usage.get(k, 0)
        valid = {i["indicator_id"] for i, _ in cands}
        for d in result.get("disclosed", []):
            if d["indicator_id"] in valid and d["confidence"] >= min_conf:
                cur.execute("""insert into page_triage (run_id, doc_id, page, indicator_id, source, confidence)
                               values (%s,%s,%s,%s,'model',%s)
                               on conflict (run_id, doc_id, page, indicator_id) do update set source='model', confidence=excluded.confidence""",
                            (run_id, doc_id, page, d["indicator_id"], d["confidence"]))
    cur.execute("""update extraction_runs set n_pages_scanned = n_pages_scanned + %s, n_pages_sent = n_pages_sent + %s,
                   n_pages_skipped = n_pages_skipped + %s, n_calls = n_calls + %s,
                   input_tokens = input_tokens + %s, output_tokens = output_tokens + %s where run_id=%s""",
                (len(pages), sent, skipped, sent, usage_tot["input"] + usage_tot["cache_read"] + usage_tot["cache_write"], usage_tot["output"], run_id))
    add_cost(cur, run_id, MODEL_TRIAGE, usage_tot)
    return len(pages), sent, usage_tot


def new_run(cur, taxonomy_version, doc_ids, notes=""):
    run_id = f"run_{dt.datetime.now(dt.timezone.utc):%Y%m%dT%H%M%S}_{uuid.uuid4().hex[:6]}"
    cur.execute("""insert into extraction_runs (run_id, taxonomy_version, prompt_version, model_triage, model_extract, doc_ids, notes)
                   values (%s,%s,%s,%s,%s,%s,%s)""",
                (run_id, taxonomy_version, PROMPT_VERSION, MODEL_TRIAGE, (os.environ.get("MODEL_EXTRACT") or "claude-sonnet-5-5"), doc_ids, notes))
    return run_id


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", action="append", required=True); ap.add_argument("--min-conf", type=float, default=0.5)
    ap.add_argument("--dry", action="store_true", help="keyword prefilter only, no model calls")
    a = ap.parse_args()
    with db() as conn, conn.cursor() as cur:
        version, taxonomy = load_taxonomy(cur)
        run_id = new_run(cur, version, a.doc, "triage standalone")
        conn.commit()
        for d in a.doc:
            n, sent, usage = run_triage(cur, run_id, d, taxonomy, a.min_conf, a.dry)
            conn.commit()
            print(f"{d}: {n} pages scanned, {sent} sent to {MODEL_TRIAGE} (non-body pages skipped), tokens {usage}")
        cur.execute("update extraction_runs set status='done', finished_at=now() where run_id=%s", (run_id,))
        conn.commit()
    print("run", run_id)


if __name__ == "__main__":
    main()
