"""Shared helpers: DB, taxonomy loading, keyword matching, number/unit normalisation, quote verification."""
import os, re, sys, unicodedata
import psycopg

PROMPT_VERSION = "p0.1"   # bump when any prompt text in triage.py / extract.py changes


def db():
    url = os.environ.get("DATABASE_URL") or sys.exit("DATABASE_URL not set")
    return psycopg.connect(url)


def load_taxonomy(cur):
    cur.execute("select version from taxonomy_versions where is_current")
    r = cur.fetchone()
    if not r: sys.exit("no current taxonomy version — run taxonomy_import.py first")
    version = r[0]
    cur.execute("""select indicator_id, label, label_id, pillar, value_type, unit_allowed, multiplier_words, definition,
                          boundary_rule, period_rule, keywords_id, keywords_en, negative_keywords, example_quotes,
                          extraction_notes, gri, ojk_pojk51
                   from indicators where status = 'active' order by sort_order""")
    cols = [d[0] for d in cur.description]
    return version, [dict(zip(cols, row)) for row in cur.fetchall()]


# ---------------------------------------------------------------------------
# Keyword routing
# ---------------------------------------------------------------------------
def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    return re.sub(r"\s+", " ", s).lower()


def keyword_hits(page_text: str, ind: dict):
    """Returns (positive_hits, negative_hits) — lists of matched keyword strings."""
    t = _norm(page_text)
    pos = [k for k in (ind.get("keywords_id") or []) + (ind.get("keywords_en") or []) if _norm(k) in t]
    neg = [k for k in (ind.get("negative_keywords") or []) if _norm(k) in t]
    return pos, neg


# ---------------------------------------------------------------------------
# Numbers and units (code, never the model)
# ---------------------------------------------------------------------------
MULT = {"ribu": 1e3, "thousand": 1e3, "'000": 1e3, "000s": 1e3, "juta": 1e6, "million": 1e6, "mn": 1e6, "miliar": 1e9,
        "milyar": 1e9, "billion": 1e9, "bn": 1e9, "triliun": 1e12, "trillion": 1e12}


def parse_number(s: str):
    """Parse '1.234.567,89' (id) or '1,234,567.89' (en) or '1234567' -> float. None if not a number."""
    if s is None: return None
    s = str(s).strip().replace("−", "-").replace("(", "-").replace(")", "")
    s = re.sub(r"[^\d,.\-]", "", s)
    if not re.search(r"\d", s): return None
    if "," in s and "." in s:
        # whichever separator comes last is the decimal mark
        if s.rfind(",") > s.rfind("."): s = s.replace(".", "").replace(",", ".")
        else: s = s.replace(",", "")
    elif "," in s:
        parts = s.split(",")
        s = s.replace(",", "") if all(len(p) == 3 for p in parts[1:]) else s.replace(",", ".")
    elif "." in s:
        parts = s.split(".")
        s = s.replace(".", "") if all(len(p) == 3 for p in parts[1:]) else s
    try: return float(s)
    except ValueError: return None


def normalise(value_as_printed: str, unit_as_printed: str, multiplier_as_printed: str, ind: dict):
    """-> (value_normalised, unit_normalised, gate_unit)"""
    v = parse_number(value_as_printed)
    if v is None: return None, None, None
    m = 1.0
    mw = _norm(multiplier_as_printed or "")
    for k, f in MULT.items():
        if k in mw: m = f; break
    allowed = ind.get("unit_allowed") or []
    u = (unit_as_printed or "").strip()
    un = _norm(u)
    # canonical unit = first allowed; accept aliases loosely
    canon = allowed[0] if allowed else u
    gate = (not allowed) or any(_norm(a) == un or _norm(a) in un or un in _norm(a) for a in allowed if a)
    # common scale aliases
    if canon == "tCO2e":
        if "kt" in un: m *= 1e3; un = "tco2e"
        elif "mt" in un and "mtco2e" in un: m *= 1e6; un = "tco2e"
        gate = gate or "co2" in un
    if canon == "GJ" and "tj" == un: m *= 1e3
    if canon == "megalitres" and un in ("m3", "m³", "meter kubik", "cubic metres"): m *= 1e-3
    if canon == "tonnes" and un == "kg": m *= 1e-3
    return v * m, canon if gate else u, gate


# ---------------------------------------------------------------------------
# Quote verification: the hallucination gate
# ---------------------------------------------------------------------------
def _squash(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    s = s.replace(" ", " ").replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"[\s\-–—]+", "", s).lower()


def quote_on_page(quote: str, page_text: str) -> bool:
    if not quote or len(quote.strip()) < 8: return False
    return _squash(quote) in _squash(page_text)


def period_matches(period_as_printed: str, fy: int) -> bool:
    if not period_as_printed: return False
    return str(fy) in period_as_printed
