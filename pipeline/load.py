"""Load extraction-pipeline output into the SANARA Intelligence database.

Usage:
  pip install psycopg[binary]
  export DATABASE_URL=postgresql://...   (Supabase > Project Settings > Database)
  python3 -I pipeline/load.py --documents path/to/documents.csv --observations path/to/observations.csv

Expected columns
  documents.csv:    doc_id, ticker, doc_type, fiscal_year, language, title, source_url, storage_path,
                    sha256, page_count, published_date, assurance_provider, assurance_level, assurance_standard
  observations.csv: ticker, indicator_id, period_fy, value_num, value_text, value_bool, unit, scope_note,
                    doc_id, page, quote, quote_verified, extraction_method, extraction_model,
                    extraction_run_id, confidence

Rules enforced here (mirrors the schema):
  * every observation needs doc_id, page, quote — rows without provenance are rejected, not defaulted
  * a re-load of the same (ticker, indicator, period, doc) with a different value inserts a NEW row and
    marks the previous one superseded (supersede_reason='correction'); nothing is overwritten
  * is_sample is always false for loaded rows; sample rows are deleted once real data for that ticker lands
"""
import argparse, csv, os, sys
import psycopg

def nz(v):
    return None if v in ("", None, "NA", "NaN") else v

def to_bool(v):
    v = nz(v)
    if v is None: return None
    return str(v).strip().lower() in ("1", "true", "t", "yes", "y")

def load_documents(cur, path):
    n = 0
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            cur.execute("""
              insert into documents (doc_id, ticker, doc_type, fiscal_year, language, title, source_url, storage_path,
                                     sha256, page_count, published_date, assurance_provider, assurance_level, assurance_standard)
              values (%(doc_id)s, %(ticker)s, %(doc_type)s, %(fiscal_year)s, coalesce(%(language)s,'id'), %(title)s,
                      %(source_url)s, %(storage_path)s, %(sha256)s, %(page_count)s, %(published_date)s,
                      %(assurance_provider)s, %(assurance_level)s, %(assurance_standard)s)
              on conflict (doc_id) do update set
                title = excluded.title, source_url = excluded.source_url, storage_path = excluded.storage_path,
                page_count = excluded.page_count, published_date = excluded.published_date,
                assurance_provider = excluded.assurance_provider, assurance_level = excluded.assurance_level,
                assurance_standard = excluded.assurance_standard
            """, {k: nz(r.get(k)) for k in (
                "doc_id","ticker","doc_type","fiscal_year","language","title","source_url","storage_path",
                "sha256","page_count","published_date","assurance_provider","assurance_level","assurance_standard")})
            n += 1
    return n

def load_observations(cur, path):
    n, rejected, superseded = 0, 0, 0
    tickers = set()
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if not (nz(r.get("doc_id")) and nz(r.get("page")) and nz(r.get("quote"))):
                rejected += 1
                print(f"REJECTED (no provenance): {r.get('ticker')} {r.get('indicator_id')} {r.get('period_fy')}", file=sys.stderr)
                continue
            p = {
                "ticker": r["ticker"], "indicator_id": r["indicator_id"], "period_fy": int(r["period_fy"]),
                "value_num": nz(r.get("value_num")), "value_text": nz(r.get("value_text")),
                "value_bool": to_bool(r.get("value_bool")), "unit": nz(r.get("unit")),
                "scope_note": nz(r.get("scope_note")), "doc_id": r["doc_id"], "page": int(r["page"]),
                "quote": r["quote"], "quote_verified": bool(to_bool(r.get("quote_verified"))),
                "extraction_method": nz(r.get("extraction_method")) or "llm",
                "extraction_model": nz(r.get("extraction_model")), "extraction_run_id": nz(r.get("extraction_run_id")),
                "confidence": nz(r.get("confidence")),
            }
            # supersede an existing current row for the same key if the value changed
            cur.execute("""
              select obs_id, value_num, value_text, value_bool from observations
              where ticker=%(ticker)s and indicator_id=%(indicator_id)s and period_fy=%(period_fy)s
                and doc_id=%(doc_id)s and superseded_by is null and is_sample=false
            """, p)
            prev = cur.fetchone()
            cur.execute("""
              insert into observations (ticker, indicator_id, period_fy, value_num, value_text, value_bool, unit, scope_note,
                                        doc_id, page, quote, quote_verified, extraction_method, extraction_model,
                                        extraction_run_id, confidence, source_org, is_sample)
              values (%(ticker)s, %(indicator_id)s, %(period_fy)s, %(value_num)s, %(value_text)s, %(value_bool)s, %(unit)s,
                      %(scope_note)s, %(doc_id)s, %(page)s, %(quote)s, %(quote_verified)s, %(extraction_method)s,
                      %(extraction_model)s, %(extraction_run_id)s, %(confidence)s, 'SANARA', false)
              returning obs_id
            """, p)
            new_id = cur.fetchone()[0]
            if prev:
                same = (str(prev[1]) == str(p["value_num"]) and prev[2] == p["value_text"] and prev[3] == p["value_bool"])
                if same:
                    # identical reload: drop the duplicate we just inserted
                    cur.execute("delete from observations where obs_id=%s", (new_id,))
                    continue
                cur.execute("update observations set superseded_by=%s, supersede_reason='correction' where obs_id=%s",
                            (new_id, prev[0]))
                superseded += 1
            tickers.add(p["ticker"])
            n += 1
    for t in tickers:
        cur.execute("delete from observations where ticker=%s and is_sample=true", (t,))
        cur.execute("update issuers set coverage_status='covered', coverage_since=coalesce(coverage_since, current_date), updated_at=now() where ticker=%s", (t,))
    return n, rejected, superseded

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--documents")
    ap.add_argument("--observations")
    a = ap.parse_args()
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL not set")
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        if a.documents:
            print("documents upserted:", load_documents(cur, a.documents))
        if a.observations:
            n, rej, sup = load_observations(cur, a.observations)
            print(f"observations inserted: {n}  rejected: {rej}  superseded: {sup}")
        conn.commit()

if __name__ == "__main__":
    main()
