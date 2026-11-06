"""Shared helpers: DB, taxonomy loading, keyword matching, number/unit normalisation, quote verification."""
import os, re, sys, unicodedata
import psycopg

PROMPT_VERSION = "p0.2"   # bump when any prompt text in triage.py / extract.py changes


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
                          extraction_notes, gri, ojk_pojk51, theme, scope, allowed_values, scoring_rule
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


# Unit aliases: printed unit (normalised, lowercase) -> (canonical unit, factor to canonical).
# A unit that already contains a scale word ("Million Liters", "Juta Liter") is matched here and the
# separate multiplier is then IGNORED, so the scale is never applied twice.
UNIT_ALIASES = {
    # GHG
    "tco2e": ("tCO2e", 1), "tco₂e": ("tCO2e", 1), "ton co2e": ("tCO2e", 1), "tonnes co2e": ("tCO2e", 1),
    "ton co2 ekuivalen": ("tCO2e", 1), "tco2-e": ("tCO2e", 1),
    "ktco2e": ("tCO2e", 1e3), "ktco₂e": ("tCO2e", 1e3), "ribu ton co2e": ("tCO2e", 1e3),
    "mtco2e": ("tCO2e", 1e6), "mtco₂e": ("tCO2e", 1e6), "juta ton co2e": ("tCO2e", 1e6),
    # energy
    "gj": ("GJ", 1), "gigajoule": ("GJ", 1), "gigajoules": ("GJ", 1), "tj": ("GJ", 1e3), "terajoule": ("GJ", 1e3),
    "mwh": ("MWh", 1), "gwh": ("MWh", 1e3), "kwh": ("MWh", 1e-3),
    # water
    "megalitres": ("megalitres", 1), "megaliters": ("megalitres", 1), "ml": ("megalitres", 1),
    "million liters": ("megalitres", 1), "million litres": ("megalitres", 1), "juta liter": ("megalitres", 1),
    "million liters juta liter": ("megalitres", 1), "million liters / juta liter": ("megalitres", 1),
    "m3": ("megalitres", 1e-3), "m³": ("megalitres", 1e-3), "meter kubik": ("megalitres", 1e-3),
    "cubic metres": ("megalitres", 1e-3), "cubic meters": ("megalitres", 1e-3), "kilolitres": ("megalitres", 1e-3),
    "liter": ("megalitres", 1e-6), "litres": ("megalitres", 1e-6), "liters": ("megalitres", 1e-6),
    # mass
    "tonnes": ("tonnes", 1), "tonne": ("tonnes", 1), "ton": ("tonnes", 1), "tons": ("tonnes", 1),
    "tonnes ton": ("tonnes", 1), "kg": ("tonnes", 1e-3),
    # area / counts / money / ratios
    "ha": ("ha", 1), "hektar": ("ha", 1), "hectares": ("ha", 1),
    "count": ("count", 1), "people": ("count", 1), "orang": ("count", 1), "persons": ("count", 1),
    "people / orang": ("count", 1), "people orang": ("count", 1), "employees": ("count", 1), "karyawan": ("count", 1),
    "cases": ("count", 1), "kasus": ("count", 1), "incidents": ("count", 1),
    "rp": ("IDR", 1), "idr": ("IDR", 1), "rupiah": ("IDR", 1), "usd": ("USD", 1), "us$": ("USD", 1),
    "%": ("%", 1), "persen": ("%", 1), "percent": ("%", 1),
}
SCALE_WORDS = ("million", "juta", "ribu", "thousand", "miliar", "billion", "triliun", "'000")


def _unit_key(u: str) -> str:
    u = _norm(u).replace("₂", "2")
    return re.sub(r"\s+", " ", u.strip(" .,:;()"))


def normalise(value_as_printed: str, unit_as_printed: str, multiplier_as_printed: str, ind: dict):
    """-> (value_normalised, unit_normalised, gate_unit)

    Order: (1) unit alias lookup, which carries its own scale; (2) the separate multiplier word, applied
    only when the unit itself carries no scale word; (3) gate = canonical unit is in the indicator's allowed list.
    Intensity indicators (allowed unit contains '/') pass the gate on a numerator/denominator shape check."""
    v = parse_number(value_as_printed)
    if v is None: return None, None, None
    allowed = [a for a in (ind.get("unit_allowed") or []) if a]
    key = _unit_key(unit_as_printed or "")
    canon, factor = None, 1.0
    if key in UNIT_ALIASES:
        canon, factor = UNIT_ALIASES[key]
    else:
        for k, (c, f) in UNIT_ALIASES.items():   # longest alias contained in the printed unit
            if len(k) > 2 and k in key and (canon is None or len(k) > len(canon_key)):
                canon, factor, canon_key = c, f, k
    unit_has_scale = any(w in key for w in SCALE_WORDS)
    m = 1.0
    if not unit_has_scale:
        mw = _norm(multiplier_as_printed or "")
        if mw and mw not in ("none", "-", "n/a") and "full" not in mw:
            for k, f in MULT.items():
                if k in mw: m = f; break
    is_intensity = any("/" in a for a in allowed)
    if is_intensity:
        gate = "/" in key and ("co2" in key or "gj" in key or "mwh" in key or not allowed)
        return v * m, (unit_as_printed or "").strip(), gate
    if canon is None:
        gate = (not allowed) or any(_norm(a) == key for a in allowed)
        return v * m, (unit_as_printed or "").strip(), gate
    gate = (not allowed) or canon in allowed or any(UNIT_ALIASES.get(_unit_key(a), (None,))[0] == canon for a in allowed)
    return v * factor * m, canon, gate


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
