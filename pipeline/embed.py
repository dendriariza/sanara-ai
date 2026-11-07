"""Embed observations (and optionally document pages) for vector retrieval.

Needs VOYAGE_API_KEY. Without it, exits 0 — the app falls back to Postgres full-text search.
  python3 -I pipeline/embed.py [--pages] [--limit N]
Env: DATABASE_URL, VOYAGE_API_KEY, VOYAGE_MODEL (default voyage-4-large, 1024 dims — must match db/008 vector size)
"""
import argparse, json, os, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from common import db  # noqa: E402

MODEL = os.environ.get("VOYAGE_MODEL") or "voyage-4-large"
URL = "https://api.voyageai.com/v1/embeddings"


# Batch size by approximate tokens (~4 chars/token). Low-tier Voyage accounts allow ~10K tokens/min and 3 requests/min,
# so batches stay small and a 429 waits for the window to reset instead of failing the run.
TOKENS_PER_BATCH = int(os.environ.get("VOYAGE_BATCH_TOKENS") or 8000)
MIN_INTERVAL = float(os.environ.get("VOYAGE_MIN_INTERVAL") or 21)   # seconds between requests; 0 once a card raises the limits
_last = [0.0]


def embed(texts, input_type):
    body = json.dumps({"input": texts, "model": MODEL, "input_type": input_type, "output_dimension": 1024}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Authorization": f"Bearer {os.environ['VOYAGE_API_KEY']}",
                                                          "Content-Type": "application/json"})
    for attempt in range(30):
        gap = MIN_INTERVAL - (time.time() - _last[0])
        if gap > 0: time.sleep(gap)
        _last[0] = time.time()
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return [d["embedding"] for d in json.loads(r.read())["data"]]
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 29:
                wait = int(e.headers.get("Retry-After") or 0) or 61
                print(f"  rate-limited, waiting {wait}s", flush=True); time.sleep(wait); continue
            if e.code >= 500 and attempt < 29: time.sleep(min(60, 5 * (attempt + 1))); continue
            raise
        except Exception:
            if attempt >= 3: raise
            time.sleep(5 * (attempt + 1))


def batches(rows, text_idx):
    cur, size = [], 0
    for r in rows:
        tok = len(r[text_idx]) // 4 + 1
        if cur and size + tok > TOKENS_PER_BATCH:
            yield cur; cur, size = [], 0
        cur.append(r); size += tok
    if cur: yield cur


def vec(v): return "[" + ",".join(f"{x:.6f}" for x in v) + "]"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--pages", action="store_true"); ap.add_argument("--limit", type=int, default=5000)
    a = ap.parse_args()
    if not os.environ.get("VOYAGE_API_KEY"):
        print("VOYAGE_API_KEY not set — skipping embeddings (full-text search remains active)."); return
    with db() as conn, conn.cursor() as cur:
        cur.execute("""select obs_id, search_text from observations
                       where embedding is null and superseded_by is null and is_sample = false and search_text is not null
                       limit %s""", (a.limit,))
        rows = cur.fetchall(); n = 0
        for batch in batches(rows, 1):
            for (oid, _), e in zip(batch, embed([t for _, t in batch], "document")):
                cur.execute("update observations set embedding = %s::extensions.vector, embedded_at = now() where obs_id = %s", (vec(e), oid))
            conn.commit(); n += len(batch)
        print(f"observations embedded: {n}")
        if a.pages:
            cur.execute("""select doc_id, page, left(text, 4000) from document_pages
                           where embedding is null and char_count >= 40 and coalesce(page_kind, 'body') = 'body' limit %s""", (a.limit,))
            rows = cur.fetchall(); n = 0
            print(f"pages to embed: {len(rows)}", flush=True)
            for batch in batches(rows, 2):
                for (d, p, _), e in zip(batch, embed([t for _, _, t in batch], "document")):
                    cur.execute("update document_pages set embedding = %s::extensions.vector, embedded_at = now() where doc_id=%s and page=%s", (vec(e), d, p))
                conn.commit(); n += len(batch)
                print(f"  pages embedded: {n}/{len(rows)}", flush=True)
            print(f"pages embedded: {n}")


if __name__ == "__main__":
    main()
