"""Targeted re-extraction for datapoints an earlier run left without a published value. No triage: pages are chosen from
what the earlier run already found.

For each company:
  need   = datapoints with no current value on the site (held back by a check, or not found)
  pages  = (a) for a held-back datapoint: the pages where the earlier run found a candidate for it (best two)
           (b) workforce datapoints (total / permanent / contract employees, female employees, women in management) are
               printed in the same tables, so every needed one is also asked on the pages where any of them was found
Each page is read again with the current prompt (calculated values returned as printed inputs), gated, and the document is
re-ranked. Nothing is published here: run publish_unreviewed.py and qc_export.py afterwards.

  python3 -I pipeline/recalc.py --tickers KKGI,BJTM [--budget 4] [--family-pages 6] [--dry-run]
"""
import argparse, os, sys
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(__file__))
from common import db, load_taxonomy, table_score, calc_mode, DOC_LEVEL  # noqa: E402
from llm import MODEL_EXTRACT, add_cost  # noqa: E402
from triage import new_run  # noqa: E402
from extract import call_page, gate_and_insert, load_examples, already_extracted, WORKERS  # noqa: E402
from finalize import rank_candidates, add_gap_and_doc_rows  # noqa: E402

FAMILY = ["G10", "J01", "J02", "I01", "I02"]


def plan(cur, ticker, tax, family_pages, held_pages=2):
    """-> (doc_id, fy, {page: [indicator_id]}, need)"""
    cur.execute("""select e.indicator_id, e.doc_id, e.period_fy, e.source_kind, e.page, e.gate_quote, e.gate_period, e.gate_unit,
                          e.value_num, e.value_text, e.value_bool, e.value_normalised
                   from extractions e where e.ticker=%s and e.qc_primary and e.qc_status='pending' and e.pass_no=1
                   order by e.created_at desc""", (ticker,))
    prim = {}
    for r in cur.fetchall(): prim.setdefault(r[0], r)
    if not prim: return None, None, {}, set()
    doc_id, fy = next((r[1], r[2]) for r in prim.values() if r[3] == "page") if any(r[3] == "page" for r in prim.values()) else (next(iter(prim.values()))[1], next(iter(prim.values()))[2])
    cur.execute("""select indicator_id from observations where ticker=%s and period_fy=%s and superseded_by is null and is_sample=false
                   and review_state <> 'withdrawn' and disclosure_status not in ('not_disclosed','not_applicable')""", (ticker, fy))
    have = {r[0] for r in cur.fetchall()}
    need, held = set(), set()
    for iid, r in prim.items():
        if iid in have or iid in DOC_LEVEL or iid not in tax: continue
        kind = r[3]
        if kind == "page": need.add(iid); held.add(iid)                       # found but held back by a check
        elif kind == "gap" and calc_mode(tax[iid]): need.add(iid)             # not found, and can be calculated from a table
    pages = {}
    def add(page, iid):
        if page and page > 0 and iid not in pages.setdefault(page, []): pages[page].append(iid)
    for iid in sorted(held):
        cur.execute("""select page from extractions where ticker=%s and doc_id=%s and indicator_id=%s and source_kind='page' and disclosed
                       and qc_status='pending' group by page order by min(qc_rank) nulls last limit %s""", (ticker, doc_id, iid, held_pages))
        for (pg,) in cur.fetchall(): add(pg, iid)
    fam_need = [i for i in FAMILY if i in need]
    if fam_need:
        cur.execute("""select e.page, max(p.text) from extractions e join document_pages p on p.doc_id=e.doc_id and p.page=e.page
                       where e.ticker=%s and e.doc_id=%s and e.indicator_id = any(%s) and e.source_kind='page' and e.disclosed
                         and e.qc_status='pending' group by e.page""", (ticker, doc_id, FAMILY))
        ranked = sorted(((table_score(t or ""), pg) for pg, t in cur.fetchall()), reverse=True)[:family_pages]
        for _, pg in ranked:
            for iid in fam_need: add(pg, iid)
    return doc_id, fy, pages, need


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", required=True); ap.add_argument("--budget", type=float, default=4.0)
    ap.add_argument("--family-pages", type=int, default=6); ap.add_argument("--held-pages", type=int, default=2)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(); tickers = [t.strip().upper() for t in a.tickers.split(",") if t.strip()]
    with db() as conn, conn.cursor() as cur:
        version, taxonomy = load_taxonomy(cur); tax = {i["indicator_id"]: i for i in taxonomy}
        plans = []
        for t in tickers:
            doc_id, fy, pages, need = plan(cur, t, tax, a.family_pages, a.held_pages)
            if not doc_id: print(f"{t}: no pending rows"); continue
            n_pairs = sum(len(v) for v in pages.values())
            print(f"{t} {doc_id}: {len(need)} datapoints without a value ({', '.join(sorted(need))}); {len(pages)} pages, {n_pairs} (page, datapoint) pairs", flush=True)
            if pages: plans.append((t, doc_id, fy, pages))
        tot_pages = sum(len(p[3]) for p in plans)
        print(f"TOTAL: {len(plans)} documents, {tot_pages} pages, {sum(len(v) for p in plans for v in p[3].values())} pairs; two model calls per page")
        if a.dry_run or not plans: print("dry run, nothing sent"); return
        run_id = new_run(cur, version, [p[1] for p in plans], "recalc p1.2: held-back and calculable datapoints")
        cur.execute("update extraction_runs set budget_usd=%s where run_id=%s", (a.budget, run_id)); conn.commit()
        examples = {iid: load_examples(cur, iid) for iid in tax}
        jobs = []
        for t, doc_id, fy, pages in plans:
            cur.execute("select page, coalesce(text_clean, text), text from document_pages where doc_id=%s", (doc_id,))
            rows = cur.fetchall(); text = {p: c for p, c, _ in rows}; raw = {p: r for p, _, r in rows}
            for page in sorted(pages):
                done = already_extracted(cur, doc_id, page, version)
                inds = [tax[i] for i in pages[page] if i not in done]
                if inds: jobs.append(((t, fy, page, text.get(page, ""), text.get(page - 1, ""), text.get(page + 1, ""), inds, examples), doc_id, raw.get(page)))
        spent = lambda: (cur.execute("select coalesce(cost_usd_est,0) from extraction_runs where run_id=%s", (run_id,)), float(cur.fetchone()[0]))[1]
        stop = False; n_done = n_disc = 0
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            it = iter(jobs); pending = {}
            def submit():
                j = next(it, None)
                if j is not None: pending[ex.submit(call_page, j[0])] = j
            for _ in range(WORKERS): submit()
            while pending:
                fut = next(as_completed(list(pending))); job, doc_id, raw_page = pending.pop(fut)
                try: page, passes = fut.result()
                except Exception as e:
                    print(f"  {job[0]} page {job[2]}: FAILED {type(e).__name__}: {e}", file=sys.stderr, flush=True)
                    if "credit balance" in str(e).lower(): stop = True
                    elif not stop: submit()
                    continue
                agrs = gate_and_insert(cur, run_id, doc_id, job[0], job[1], page, raw_page or job[3], job[6], passes)
                for _, _, usage, *_ in passes:
                    cur.execute("update extraction_runs set input_tokens = input_tokens + %s, output_tokens = output_tokens + %s, n_calls = n_calls + 1 where run_id=%s",
                                (usage["input"] + usage["cache_read"] + usage["cache_write"], usage["output"], run_id))
                    add_cost(cur, run_id, MODEL_EXTRACT, usage)
                cur.execute("update extraction_runs set n_pages_extracted = n_pages_extracted + 1 where run_id=%s", (run_id,)); conn.commit()
                n_done += 1; n_disc += sum(1 for _, d in agrs.values() if d); s = spent()
                print(f"  {job[0]} page {page}: {len(job[6])} datapoints, {sum(1 for _, d in agrs.values() if d)} disclosed · est. ${s:.2f}", flush=True)
                if s >= a.budget and not stop: stop = True; print(f"BUDGET ${a.budget} reached, finishing pages already sent", flush=True)
                if not stop: submit()
        n_primary, n_pairs = rank_candidates(cur, run_id)
        n_gap, n_doc = add_gap_and_doc_rows(cur, run_id, taxonomy)
        cur.execute("update extraction_runs set status='done', finished_at=now(), budget_hit=%s where run_id=%s", (stop, run_id)); conn.commit()
        print(f"run {run_id}: {n_done}/{len(jobs)} pages read, {n_disc} disclosed results, {n_primary} primary rows after re-ranking, est. cost ${spent():.2f}"
              + (" (STOPPED EARLY)" if stop else ""))


if __name__ == "__main__":
    main()
