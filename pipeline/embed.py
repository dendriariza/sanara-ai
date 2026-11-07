"""Embed observations (and optionally document pages) for vector retrieval.

Needs VOYAGE_API_KEY. Without it, exits 0 — the app falls back to Postgres full-text search.
  python3 -I pipeline/embed.py [--pages] [--limit N]
Env: DATABASE_URL, VOYAGE_API_KEY, VOYAGE_MODEL (default voyage-4-large, 1024 dims — must match db/008 vector size)
"""
import argparse, json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from common import db  # noqa: E402

MODEL = os.environ.get("VOYAGE_MODEL") or "voyage-4-large"
URL = "https://api.voyageai.com/v1/embeddings"


def embed(texts, input_type):
    body = json.dumps({"input": texts, "model": MODEL, "input_type": input_type, "output_dimension": 1024}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Authorization": f"Bearer {os.environ['VOYAGE_API_KEY']}",
                                                          "Content-Type": "application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return [d["embedding"] for d in json.loads(r.read())["data"]]
        except Exception as e:
            if attempt == 3: raise
            time.sleep(3 * (attempt + 1))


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
        for i in range(0, len(rows), 64):
            batch = rows[i:i + 64]
            for (oid, _), e in zip(batch, embed([t for _, t in batch], "document")):
                cur.execute("update observations set embedding = %s::extensions.vector, embedded_at = now() where obs_id = %s", (vec(e), oid))
            conn.commit(); n += len(batch)
        print(f"observations embedded: {n}")
        if a.pages:
            cur.execute("""select doc_id, page, left(text, 6000) from document_pages
                           where embedding is null and char_count >= 40 limit %s""", (a.limit,))
            rows = cur.fetchall(); n = 0
            for i in range(0, len(rows), 32):
                batch = rows[i:i + 32]
                for (d, p, _), e in zip(batch, embed([t for _, _, t in batch], "document")):
                    cur.execute("update document_pages set embedding = %s::extensions.vector, embedded_at = now() where doc_id=%s and page=%s", (vec(e), d, p))
                conn.commit(); n += len(batch)
            print(f"pages embedded: {n}")


if __name__ == "__main__":
    main()
