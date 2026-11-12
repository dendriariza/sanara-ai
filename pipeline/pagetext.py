"""Cleaner page text for the model, built once at ingestion. The raw text is always kept as well.

  raw text    document_pages.text        exactly what PyMuPDF reads; the quote check and the reviewer use this
  clean text  document_pages.text_clean  what triage and extraction read:
                1. on bilingual pages the Indonesian blocks are dropped and the English kept
                2. page numbers and running headers / footers are removed
  table view  document_pages.text_layout the same page with its words kept in place on a grid (rows stay rows, a header
                sits above its column). Built after the language filter, and only for pages that carry table rows.

Rules that keep this safe:
  - nothing is dropped unless the whole report is bilingual (30-70% English) AND the page clearly carries both languages
  - an Indonesian block is kept if it holds a number that appears nowhere in the text being kept
  - short blocks, table cells and mixed-language blocks are always kept
  - only margin text that repeats across the report is stripped, never a line that carries a unit or a scale word
"""
import re, collections
from layout import layout_text, table_like

ID_WORDS = set("dan yang dengan untuk dari pada dalam ini tidak serta atau oleh sebagai kami telah akan juga perseroan perusahaan "
               "karyawan tahun kepada melalui terhadap secara bagi adalah yaitu tersebut laporan keberlanjutan jumlah sebesar lebih "
               "bahwa dapat para setiap seluruh maupun antara hingga sehingga merupakan memiliki terdapat selama kinerja pelatihan "
               "pegawai lingkungan pengelolaan penerapan kegiatan berkelanjutan nasabah masyarakat".split())
EN_WORDS = set("the and of to in for with on by as is are was were has have our we this that from its an at be which employees "
               "company year report sustainability through their these also been not or all each during between including "
               "performance training management environmental implementation activities sustainable customers community".split())
UNIT_GUARD = re.compile(r"(rp|idr|usd|juta|ribu|miliar|milyar|triliun|million|billion|thousand|trillion|%|persen|percent|"
                        r"tco2|gj|mwh|kwh|ton|orang|people|jam|hours|unit|satuan|in millions|dalam jutaan)", re.I)
NUM = re.compile(r"\d[\d.,]*\d|\d")


def block_lang(text: str) -> str:
    words = re.findall(r"[A-Za-z]+", text.lower())
    if len(words) < 5: return "neutral"
    i = sum(1 for w in words if w in ID_WORDS); e = sum(1 for w in words if w in EN_WORDS)
    if i + e < 2: return "neutral"
    share = i / (i + e)
    if share >= 0.75: return "id"
    if share <= 0.25: return "en"
    return "mixed"


def _norm_margin(s: str) -> str:
    return re.sub(r"\d+", "#", re.sub(r"\s+", " ", s.strip().lower()))


def read_blocks(page):
    """[(y0, y1, text, bbox)] in reading order, plus page height."""
    out = []
    for b in page.get_text("blocks"):
        if len(b) >= 7 and b[6] == 0 and b[4].strip():
            out.append((b[1], b[3], b[4], (b[0], b[1], b[2], b[3])))
    return out, page.rect.height or 1.0


def clean_document(pdf):
    """Returns one dict per page: {page, raw, clean, mode, raw_chars, clean_chars}. `pdf` is an open PyMuPDF document."""
    pages = []
    margin_count = collections.Counter()
    for i, page in enumerate(pdf, start=1):
        blocks, h = read_blocks(page)
        raw = page.get_text("text") or ""
        marg = set()
        for y0, y1, t, _ in blocks:
            if (y1 <= 0.09 * h or y0 >= 0.91 * h) and len(t.strip()) <= 140:
                marg.add(_norm_margin(t))
        for m in marg: margin_count[m] += 1
        pages.append((i, raw, blocks, h, page))
    n = max(1, len(pages))
    repeated = {m for m, c in margin_count.items() if c >= max(4, 0.25 * n)}
    # Is the report bilingual at all? An Indonesian report with the odd English heading must never be split.
    doc_en = doc_id = 0
    for _, _, blocks, _, _ in pages:
        for _, _, t, _ in blocks:
            l = block_lang(t)
            if l == "en": doc_en += len(t)
            elif l == "id": doc_id += len(t)
    bilingual_doc = doc_en + doc_id > 0 and 0.30 <= doc_en / (doc_en + doc_id) <= 0.70

    out = []
    for i, raw, blocks, h, page in pages:
        kept = []; dropped = []
        for y0, y1, t, box in blocks:
            s = t.strip()
            in_margin = y1 <= 0.09 * h or y0 >= 0.91 * h
            if in_margin and re.fullmatch(r"[\divxlcIVXLC .|\-–]{1,12}", s): dropped.append(box); continue    # bare page number
            if in_margin and _norm_margin(t) in repeated and not UNIT_GUARD.search(s.replace("2025", "").replace("2024", "")):
                dropped.append(box); continue                                                          # running header / footer
            kept.append((block_lang(t), t, box))
        en = sum(len(t) for l, t, _ in kept if l == "en"); idc = sum(len(t) for l, t, _ in kept if l == "id")
        mode = "single"
        if bilingual_doc and en >= 250 and idc >= 250 and min(en, idc) / max(en, idc) >= 0.35:
            mode = "split"
            keep_text = " ".join(t for l, t, _ in kept if l != "id")
            digits = lambda x: {re.sub(r"\D", "", m) for m in NUM.findall(x)}     # 12.345 (id) and 12,345 (en) are the same figure
            have = digits(keep_text)
            final = []
            for l, t, box in kept:
                if l == "id":
                    nums = digits(t)
                    if nums and not nums <= have:          # a figure that the English side does not carry: keep the block
                        final.append(t); have |= nums
                    else: dropped.append(box)
                    continue
                final.append(t)
            clean = "\n".join(x.strip() for x in final)
        else:
            clean = "\n".join(t.strip() for _, t, _ in kept)
        if len(clean.strip()) < 0.3 * len(raw.strip()) and mode != "split":     # something went wrong with the blocks: fall back
            clean, mode = raw, "raw"
        lay = layout_text(page, drop_rects=dropped if mode != "raw" else ())
        out.append({"page": i, "raw": raw, "clean": clean, "mode": mode, "raw_chars": len(raw.strip()), "clean_chars": len(clean.strip()),
                    "layout": lay if table_like(lay) else None})
    return out
