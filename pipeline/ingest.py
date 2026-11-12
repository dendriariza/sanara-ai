"""Phase 1 — ingest issuer report PDFs into SANARA Intelligence.

For each PDF:
  1. sha256 the file; build a deterministic doc_id {TICKER}_{AR|SR|FIN}_{FY}_{sha8}
  2. upload the PDF to Supabase Storage bucket `source-docs` at {ticker}/{doc_id}.pdf (skipped if present)
  3. upsert the `documents` row (page_count, sha256, storage_path, title, language guess)
  4. extract text per page with PyMuPDF and upsert `document_pages`
  5. record the run in `ingest_runs`

Usage
  pip install -r pipeline/requirements.txt
  export DATABASE_URL=postgresql://...            (Supabase > Settings > Database > Session pooler)
  export SUPABASE_URL=https://<ref>.supabase.co
  export SUPABASE_SECRET_KEY=sb_secret_...        (server-only key; never commit)

  # one file
  python3 -I pipeline/ingest.py --ticker ADRO --type SR --fy 2024 --file "~/reports/ADRO_SR_2024.pdf"

  # a folder, with filenames like TICKER_TYPE_FY.pdf (e.g. ADRO_SR_2024.pdf, BBCA_AR_2023.pdf)
  python3 -I pipeline/ingest.py --dir ~/reports

Notes
  * Re-running on the same file is a no-op for Storage and documents (same sha -> same doc_id) and
    refreshes document_pages. A different file for the same ticker/type/FY gets a NEW doc_id; the old
    row stays (point-in-time), and observations keep pointing at the document they came from.
  * Scanned pages (little or no extractable text) are flagged needs_ocr=true and left for a later OCR pass.
"""
import argparse, hashlib, os, re, sys, uuid, datetime as dt
from pathlib import Path

import pymupdf as fitz  # PyMuPDF
import psycopg
sys.path.insert(0, os.path.dirname(__file__))
from common import page_kind  # noqa: E402
from pagetext import clean_document  # noqa: E402
from supabase import create_client

TYPE_MAP = {"AR": "annual_report", "SR": "sustainability_report", "FIN": "idx_financials"}
TITLE_MAP = {"AR": "Laporan Tahunan", "SR": "Laporan Keberlanjutan", "FIN": "Laporan Keuangan (IDX)"}
BUCKET = "source-docs"
TOOL_VERSION = f"ingest.py/0.1 pymupdf={fitz.version[0]}"

ID_HINTS = re.compile(r"\b(dan|yang|dengan|untuk|perusahaan|laporan|tahun|keberlanjutan)\b", re.I)
EN_HINTS = re.compile(r"\b(the|and|with|for|company|report|year|sustainability)\b", re.I)


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def guess_lang(text: str) -> str | None:
    i, e = len(ID_HINTS.findall(text)), len(EN_HINTS.findall(text))
    if i + e < 5: return None
    if i > 3 * e: return "id"
    if e > 3 * i: return "en"
    return "mixed"


def looks_tabular(text: str) -> bool:
    lines = [l for l in text.splitlines() if l.strip()]
    if len(lines) < 8: return False
    numeric = sum(1 for l in lines if re.fullmatch(r"[\s\d.,()%\-–]+", l.strip()))
    return numeric / len(lines) > 0.35


def parse_name(p: Path):
    m = re.match(r"^([A-Z]{4})_(AR|SR|FIN)_(20\d{2})", p.stem.upper())
    if not m:
        return None
    return m.group(1), m.group(2), int(m.group(3))


def ingest_one(cur, sb, run_id: str, ticker: str, dtype: str, fy: int, path: Path, source_url: str | None):
    sha = sha256_of(path)
    doc_id = f"{ticker}_{dtype}_{fy}_{sha[:8]}"
    storage_path = f"{ticker}/{doc_id}.pdf"

    # 2. Storage (idempotent)
    existing = sb.storage.from_(BUCKET).list(ticker, {"search": f"{doc_id}.pdf"})
    if not any(o.get("name") == f"{doc_id}.pdf" for o in existing):
        with open(path, "rb") as f:
            sb.storage.from_(BUCKET).upload(storage_path, f, {"content-type": "application/pdf"})
        uploaded = True
    else:
        uploaded = False

    # 4. pages
    pdf = fitz.open(path)
    n_pages = pdf.page_count
    sample_text = ""
    rows = []
    for p in clean_document(pdf):
        i, text = p["page"], p["raw"]
        cc = len(text.strip())
        rows.append((doc_id, i, text, cc, looks_tabular(text), cc < 40, guess_lang(text), page_kind(text), p["clean"], p["mode"], p["layout"]))
        if i <= 5: sample_text += text
    pdf.close()

    # 3. documents
    cur.execute("""
      insert into documents (doc_id, ticker, doc_type, fiscal_year, language, title, source_url, storage_path, sha256, page_count)
      values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
      on conflict (doc_id) do update set storage_path = excluded.storage_path, page_count = excluded.page_count,
        language = excluded.language, source_url = coalesce(excluded.source_url, documents.source_url)
    """, (doc_id, ticker, TYPE_MAP[dtype], fy, guess_lang(sample_text) or "id",
          f"{TITLE_MAP[dtype]} {fy}", source_url, storage_path, sha, n_pages))

    # retire the seed placeholder row for this ticker/type/FY if one exists (sha != real)
    cur.execute("""
      delete from documents d where d.ticker=%s and d.doc_type=%s and d.fiscal_year=%s and d.doc_id<>%s
        and d.storage_path is null and not exists (select 1 from observations o where o.doc_id = d.doc_id)
    """, (ticker, TYPE_MAP[dtype], fy, doc_id))

    cur.executemany("""
      insert into document_pages (doc_id, page, text, char_count, has_tables, needs_ocr, lang_guess, page_kind, text_clean, clean_mode, text_layout)
      values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
      on conflict (doc_id, page) do update set text = excluded.text, char_count = excluded.char_count,
        has_tables = excluded.has_tables, needs_ocr = excluded.needs_ocr, lang_guess = excluded.lang_guess, page_kind = excluded.page_kind,
        text_clean = excluded.text_clean, clean_mode = excluded.clean_mode, text_layout = excluded.text_layout
    """, rows)

    ocr = sum(1 for r in rows if r[5])
    print(f"{doc_id}: {n_pages} pages, {ocr} need OCR, storage {'uploaded' if uploaded else 'exists'}")
    return n_pages


GENERIC = set("pt tbk persero bank indonesia indonesian the of and resources energy energi group sumber daya mineral tambang mining coal".split())
TYPE_WORDS = {"SR": ("sustainability report", "laporan keberlanjutan"), "AR": ("annual report", "laporan tahunan"), "FIN": ("laporan keuangan", "financial statement")}


def check_document(cur, path: Path, ticker: str, dtype: str, fy: int, min_pages: int = 40):
    """Before ingesting a fetched file: is this the right company, year and report type, and a full report?
    Returns a list of problems (empty = passed)."""
    cur.execute("select name, coalesce(former_name,''), coalesce(array_to_string(aliases,' '),'') from issuers where ticker=%s", (ticker,))
    r = cur.fetchone()
    if not r: return [f"{ticker} is not in the issuers table"]
    pdf = fitz.open(path); n = pdf.page_count
    head = " ".join((pdf[i].get_text("text") or "") for i in range(min(n, 12))).lower()
    pdf.close()
    problems = []
    if n < min_pages: problems.append(f"only {n} pages (a summary, not the full report?)")
    names = re.findall(r"[a-z]+", " ".join(r).lower())
    distinctive = [w for w in names if w not in GENERIC and len(w) >= 3]
    if not (ticker.lower() in head or any(w in head for w in distinctive)):
        problems.append(f"company name not found on the first pages (looked for {distinctive[:6]})")
    if str(fy) not in head: problems.append(f"year {fy} not found on the first pages")
    if not any(w in head for w in TYPE_WORDS.get(dtype, ())): problems.append(f"'{TYPE_WORDS[dtype][0]}' not found on the first pages")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file"); ap.add_argument("--ticker"); ap.add_argument("--type", choices=TYPE_MAP.keys())
    ap.add_argument("--fy", type=int); ap.add_argument("--url", help="issuer/IDX source URL of the PDF")
    ap.add_argument("--dir", help="folder of TICKER_TYPE_FY.pdf files")
    ap.add_argument("--check", action="store_true", help="refuse the file unless company, year, report type and length look right")
    a = ap.parse_args()

    db_url = os.environ.get("DATABASE_URL") or sys.exit("DATABASE_URL not set")
    sb_url = os.environ.get("SUPABASE_URL") or sys.exit("SUPABASE_URL not set")
    sb_key = os.environ.get("SUPABASE_SECRET_KEY") or sys.exit("SUPABASE_SECRET_KEY not set")
    sb = create_client(sb_url, sb_key)

    jobs = []
    if a.dir:
        for p in sorted(Path(a.dir).expanduser().glob("*.pdf")):
            parsed = parse_name(p)
            if parsed: jobs.append((*parsed, p, None))
            else: print(f"skip (name not TICKER_TYPE_FY.pdf): {p.name}", file=sys.stderr)
    elif a.file and a.ticker and a.type and a.fy:
        jobs.append((a.ticker.upper(), a.type, a.fy, Path(a.file).expanduser(), a.url))
    else:
        sys.exit("give --dir, or --file with --ticker --type --fy")

    run_id = f"ingest_{dt.datetime.now(dt.timezone.utc):%Y%m%dT%H%M%S}_{uuid.uuid4().hex[:6]}"
    total_pages = 0
    with psycopg.connect(db_url) as conn, conn.cursor() as cur:
        cur.execute("insert into ingest_runs (run_id, tool_version) values (%s, %s)", (run_id, TOOL_VERSION))
        conn.commit()
        for ticker, dtype, fy, path, url in jobs:
            if a.check:
                problems = check_document(cur, path, ticker, dtype, fy)
                if problems:
                    print(f"CHECK FAILED {ticker} {dtype} {fy}: " + "; ".join(problems))
                    sys.exit(2)
                print(f"CHECK PASSED {ticker} {dtype} {fy}")
            total_pages += ingest_one(cur, sb, run_id, ticker, dtype, fy, path, url)
            conn.commit()
        cur.execute("update ingest_runs set finished_at = now(), n_documents = %s, n_pages = %s where run_id = %s",
                    (len(jobs), total_pages, run_id))
        conn.commit()
    print(f"run {run_id}: {len(jobs)} documents, {total_pages} pages")


if __name__ == "__main__":
    main()
