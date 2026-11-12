"""Build document_pages.text_clean for documents already ingested (downloads the PDF from Storage; no model calls).

  python3 pipeline/clean_pages.py --doc BBRI_SR_2025_xxxx [--doc ...]     or  --all
Prints, per document, how much text the model will now read compared with before.
"""
import argparse, os, sys, tempfile
import pymupdf as fitz
sys.path.insert(0, os.path.dirname(__file__))
from common import db  # noqa: E402
from pagetext import clean_document  # noqa: E402
from supabase import create_client

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--doc", action="append"); ap.add_argument("--all", action="store_true"); ap.add_argument("--show", type=int, default=0, help="print what was dropped on the first N split pages")
    a = ap.parse_args()
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"])
    with db() as conn, conn.cursor() as cur:
        if a.all: cur.execute("select doc_id, storage_path from documents where storage_path is not null and doc_type <> 'web_snapshot' order by doc_id")
        else: cur.execute("select doc_id, storage_path from documents where doc_id = any(%s)", (a.doc or [],))
        for doc_id, path in cur.fetchall():
            if not path: print(doc_id, "no stored PDF, skipped"); continue
            data = sb.storage.from_("source-docs").download(path)
            with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
                f.write(data); f.flush()
                pdf = fitz.open(f.name); pages = clean_document(pdf); pdf.close()
            cur.executemany("update document_pages set text_clean=%s, clean_mode=%s, text_layout=%s where doc_id=%s and page=%s",
                            [(p["clean"], p["mode"], p["layout"], doc_id, p["page"]) for p in pages])
            raw = sum(p["raw_chars"] for p in pages); cl = sum(p["clean_chars"] for p in pages)
            split = sum(1 for p in pages if p["mode"] == "split")
            for p in [p for p in pages if p["mode"] == "split"][10:10 + a.show]:
                dropped = [l.strip() for l in p["raw"].split("\n") if l.strip() and l.strip() not in p["clean"]]
                print(f"  -- page {p['page']}: {p['raw_chars']} -> {p['clean_chars']} chars; dropped sample: " + " / ".join(dropped[:8])[:600], flush=True)
            print(f"{doc_id}: {len(pages)} pages, {split} bilingual pages split, text {raw:,} -> {cl:,} chars ({100 * (1 - cl / max(1, raw)):.0f}% less); "
                  f"table view on {sum(1 for p in pages if p['layout'])} pages ({sum(len(p['layout'] or '') for p in pages):,} chars)", flush=True)
        conn.commit()

if __name__ == "__main__":
    main()
