"""Shared helpers: DB, taxonomy loading, keyword matching, number/unit normalisation, quote verification."""
import os, re, sys, unicodedata
import psycopg

PROMPT_VERSION = "p1.3"   # p1.3: table view (words kept in place), year checked by column position, second pass reads the page image. p1.2: calculated values returned as printed inputs, arithmetic and checks done in code (p1.1: English keywords + cleaned page text)
_OLD = "p1.0"   # bump when any prompt text in triage.py / extract.py changes

# Datapoints that are not on a report page: derived from the documents table (rule) or entered by the reviewer (manual)
DOC_LEVEL = {"G01": "rule", "G02": "rule"}          # never on a page: derived from the documents table
MANUAL_FALLBACK = {"E03", "E04"}                     # usually external (IDX, rating providers): a manual row is added when no page has it

# Indonesian / English synonyms used to widen the QC team's keywords without editing their list.
# Each keyword is matched as written AND with any of these words swapped for a synonym.
SYNONYMS = {
    "karyawan": ["pegawai", "pekerja", "tenaga kerja", "insan", "employee", "employees", "staff"],
    "pegawai": ["karyawan", "pekerja", "tenaga kerja", "insan", "employee", "employees"],
    "pekerja": ["karyawan", "pegawai", "tenaga kerja", "worker", "workers"],
    "perempuan": ["wanita", "female", "women"], "wanita": ["perempuan", "female", "women"],
    "laki-laki": ["pria", "male", "men"],
    "pelatihan": ["training", "pengembangan kompetensi", "pembelajaran", "learning"],
    "jumlah": ["total", "banyaknya"], "total": ["jumlah"],
    "rasio": ["ratio", "perbandingan"], "tingkat": ["rate", "persentase", "level"],
    "turnover": ["perputaran", "attrition", "pengunduran diri", "resign"],
    "promosi": ["promotion", "kenaikan jabatan", "dipromosikan"],
    "cuti": ["leave"], "kecelakaan": ["accident", "insiden", "injury"],
    "upah": ["gaji", "remunerasi", "wage", "salary"], "gaji": ["upah", "remunerasi", "salary"],
    "disabilitas": ["difabel", "disability", "disabilities", "berkebutuhan khusus"],
    "sertifikasi": ["certification", "certified", "tersertifikasi", "sertifikat"],
    "relawan": ["volunteer", "volunteers", "sukarelawan", "voluntary"],
    "keterlibatan": ["engagement", "keterikatan"], "kepuasan": ["satisfaction"],
    "fleksibel": ["flexible", "flexibility", "hybrid"],
    "hijau": ["green"], "green": ["hijau"],
}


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
    tax = [dict(zip(cols, row)) for row in cur.fetchall()]
    from keywords_en import KEYWORDS_EN
    for ind in tax:      # the QC team's keywords first, then the built-in English set (never replacing theirs)
        have = [k for k in (ind.get("keywords_en") or [])]
        low = {k.lower() for k in have + (ind.get("keywords_id") or [])}
        ind["keywords_en"] = have + [k for k in KEYWORDS_EN.get(ind["indicator_id"], []) if k.lower() not in low]
    return version, tax


# ---------------------------------------------------------------------------
# Keyword routing
# ---------------------------------------------------------------------------
def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    return re.sub(r"\s+", " ", s).lower()


def _variants(keyword: str):
    """The keyword plus one-word synonym substitutions (one swap at a time)."""
    k = _norm(keyword); out = {k}
    words = k.split()
    for i, w in enumerate(words):
        for s in SYNONYMS.get(w, []):
            out.add(" ".join(words[:i] + [s] + words[i + 1:]))
    return out


def keyword_hits(page_text: str, ind: dict):
    """Returns (positive_hits, negative_hits) — lists of matched keyword strings (as written by the QC team).
    A keyword hits if it or a synonym variant of it is on the page."""
    t = _norm(page_text)
    pos = [k for k in (ind.get("keywords_id") or []) + (ind.get("keywords_en") or []) if any(v in t for v in _variants(k))]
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
    "rp ribu": ("IDR", 1e3), "ribu rupiah": ("IDR", 1e3), "idr thousand": ("IDR", 1e3), "rp juta": ("IDR", 1e6), "juta rupiah": ("IDR", 1e6),
    "idr million": ("IDR", 1e6), "rp miliar": ("IDR", 1e9), "miliar rupiah": ("IDR", 1e9), "idr billion": ("IDR", 1e9),
    "rp million": ("IDR", 1e6), "million rupiah": ("IDR", 1e6), "rp billion": ("IDR", 1e9), "billion rupiah": ("IDR", 1e9),
    "rp trillion": ("IDR", 1e12), "trillion rupiah": ("IDR", 1e12), "rp milyar": ("IDR", 1e9), "milyar rupiah": ("IDR", 1e9),
    "rp triliun": ("IDR", 1e12), "triliun rupiah": ("IDR", 1e12), "idr trillion": ("IDR", 1e12),
    "jam": ("hours", 1), "hours": ("hours", 1), "hour": ("hours", 1),
    "%": ("%", 1), "persen": ("%", 1), "percent": ("%", 1),
}
SCALE_WORDS = ("million", "juta", "ribu", "thousand", "miliar", "milyar", "billion", "triliun", "trillion", "'000")


def _unit_key(u: str) -> str:
    u = _norm(u).replace("₂", "2")
    return re.sub(r"\s+", " ", u.strip(" .,:;()"))


def canon_of(unit: str):
    """Canonical unit and factor for a printed or allowed unit string, by exact alias then longest contained alias."""
    key = _unit_key(unit or "")
    if not key: return None, 1.0
    if key in UNIT_ALIASES: return UNIT_ALIASES[key]
    if "%" in key: return "%", 1.0
    best = None
    for k, (c, f) in UNIT_ALIASES.items():
        if len(k) > 2 and k in key and (best is None or len(k) > len(best[0])):
            best = (k, c, f)
    return (best[1], best[2]) if best else (None, 1.0)


UNCHECKED_PREFIXES = ("ratio", "score", "rate", "hours", "index", "x")   # unit gate not meaningful; value taken as printed


def recording_scale(unit: str) -> float:
    """Scale word inside a recording unit ('IDR million' -> 1e6, 'IDR billion' -> 1e9), 1 otherwise."""
    key = _unit_key(unit or "")
    for k, f in MULT.items():
        if re.search(r"(^|\s)" + re.escape(k) + r"(\s|$)", key): return f
    return 1.0


def parse_ratio(s: str):
    """'1 : 1.000' -> 1.0, '1:1' -> 1.0, '1 : 0,97' -> 0.97, '1,1 : 1,0' -> 1.1 (the term that is not 1; otherwise second over first).
    None if not an a:b ratio."""
    m = re.fullmatch(r"\s*([\d.,]+)\s*:\s*([\d.,]+)\s*", s or "")
    if not m: return None
    def dec(x):
        x = x.strip()
        if re.fullmatch(r"\d+[.,]\d+", x) and len(re.split(r"[.,]", x)) == 2: return float(x.replace(",", "."))
        return parse_number(x)
    a, b = dec(m.group(1)), dec(m.group(2))
    if a in (None, 0) or b is None: return None
    if a == 1: return round(b, 6)                 # 1 : 1.05
    if b == 1: return round(a, 6)                 # 1,1 : 1,0  (the same ratio written the other way round)
    return round(b / a, 6)


_NUM_TOKEN = re.compile(r"\d[\d.,]*\d|\d")
_SPACED = re.compile(r"\d{1,3}(?: \d{3})+")       # '1 968': a space as the thousands separator


def _digits(x) -> str:
    return re.sub(r"\D", "", str(x or ""))


# Small counts are often written as words ("zero fatalities", "dua kasus", "no employees with disabilities").
NUMBER_WORDS = {
    0: ["zero", "no", "nil", "none", "nihil", "nol", "tidak ada", "tidak terdapat", "tanpa"],
    1: ["one", "satu", "a single"], 2: ["two", "dua"], 3: ["three", "tiga"], 4: ["four", "empat"], 5: ["five", "lima"],
    6: ["six", "enam"], 7: ["seven", "tujuh"], 8: ["eight", "delapan"], 9: ["nine", "sembilan"], 10: ["ten", "sepuluh"],
    11: ["eleven", "sebelas"], 12: ["twelve", "dua belas"],
}


def word_number(text: str):
    """'zero', 'nol', 'no employees', 'tidak ada', 'two' -> 0.0 / 2.0. None when the text is not a small number written as a word."""
    t = re.sub(r"\s+", " ", re.sub(r"[^a-z ]", " ", (text or "").lower())).strip()
    if not t or len(t.split()) > 4: return None
    for n, ws in NUMBER_WORDS.items():
        if any(t == w or t.startswith(w + " ") for w in ws): return float(n)
    return None


def stated_zero(ind: dict, res: dict):
    """The model says the datapoint is disclosed but gave no parseable number: a value written as a word, or a plain statement
    of none where the methodology accepts zero."""
    v = word_number(res.get("value_as_printed")) if (res.get("value_as_printed") or "").strip() else word_number(res.get("value_text"))
    if v is None and "0 is valid" in (ind.get("scoring_rule") or "").lower() and _word_in_quote(0, res.get("quote") or ""): v = 0.0
    return v


def _word_in_quote(v, quote: str) -> bool:
    if v is None or not float(v).is_integer() or int(v) not in NUMBER_WORDS: return False
    q = (quote or "").lower()
    return any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", q) for w in NUMBER_WORDS[int(v)])


def _token_in_quote(tok: str, quote: str) -> bool:
    """One printed number is in the quote as a whole number, not as part of another number or of two neighbouring table cells."""
    d, v = _digits(tok), parse_number(tok)
    if not d: return False
    q = quote or ""
    for t in _NUM_TOKEN.findall(q):
        if _digits(t) == d: return True
        tv = parse_number(t)
        if v is not None and tv is not None and abs(tv - v) <= 1e-9 * max(1.0, abs(v)): return True      # 7.4 = 7.40, 52 = 52,0
    if len(d) >= 4 and any(_digits(t) == d for t in _SPACED.findall(q)): return True
    return _word_in_quote(v, q)


def number_in_quote(value_as_printed: str, quote: str) -> bool:
    """The figure itself must be in the quote: every number in the printed value appears in the quote as a whole number.
    (Until p1.2 this compared digit strings with spaces removed, which could match across two table cells.)"""
    toks = _NUM_TOKEN.findall(value_as_printed or "")
    return bool(toks) and all(_token_in_quote(t, quote) for t in toks)


# ---------------------------------------------------------------------------
# Calculated values: the model returns the printed inputs, the code does the arithmetic and the checks
# ---------------------------------------------------------------------------
SPLIT_SUM_OK = {"G10", "J01", "J02"}     # headcounts often printed only as a male / female split on one table row
CALC_NOTES = {
    "I02": "When calculating from a table of employees by level and gender: management = mid-level and above "
           "(mid-level / manager, senior, executive). Entry level, staff and non-staff are not management. "
           "Name the levels counted in boundary_note.",
}


def calc_mode(ind: dict):
    """'share' (numerator / denominator x 100), 'sum', or None when the methodology does not allow a calculation."""
    rule = (ind.get("scoring_rule") or "").lower()
    canon = canon_of(((ind.get("unit_allowed") or [""])[0]) or "")[0]
    if "calculat" in rule:
        return "share" if canon == "%" else ("sum" if canon == "count" else None)
    return "sum" if ind.get("indicator_id") in SPLIT_SUM_OK else None


def component_in_quote(comp, quote: str) -> bool:
    """A printed calculation input must be in the quote as a whole number ('92' does not match '1.920')."""
    toks = _NUM_TOKEN.findall(str(comp or ""))
    return len(toks) == 1 and _token_in_quote(toks[0], quote)


def calc_value(res: dict, ind: dict):
    """None when the model gave no calculation inputs. Otherwise
    {value, expr, ok, why, num_total, den_total}: ok only when the calculation is allowed for the datapoint,
    every input is readable and inside the quote, and the arithmetic is valid."""
    num = [str(x).strip() for x in (res.get("calc_numerator") or []) if str(x).strip()]
    den = [str(x).strip() for x in (res.get("calc_denominator") or []) if str(x).strip()]
    if not num: return None
    out = {"value": None, "expr": "", "ok": False, "why": "", "num_total": None, "den_total": None}
    mode = calc_mode(ind)
    if len(num) + len(den) > 12: out["why"] = "more than 12 calculation inputs: needs a reviewer"; return out
    n, d = [parse_number(x) for x in num], [parse_number(x) for x in den]
    if any(v is None or v < 0 for v in n + d): out["why"] = "calculation input not a readable number"; return out
    plus = lambda xs: " + ".join(xs) if len(xs) == 1 else "(" + " + ".join(xs) + ")"
    out["num_total"] = sum(n); out["den_total"] = sum(d) if d else None
    if mode == "sum" or (mode is None and not den):
        if den: out["why"] = "a sum takes no denominator"; return out
        if len(n) < 2: out["why"] = "a sum needs at least two printed inputs"; return out
        v = sum(n); out["value"] = int(v) if float(v).is_integer() else round(v, 4)
        out["expr"] = f"{' + '.join(num)} = {out['value']:g}"
    else:
        if not den or sum(d) <= 0: out["why"] = "a share needs a denominator"; return out
        v = round(sum(n) / sum(d) * 100, 2)
        if v > 100: out["why"] = "share above 100%"; return out
        out["value"] = v; out["expr"] = f"{plus(num)} ÷ {plus(den)} × 100 = {v:g}"
    if mode is None: out["why"] = "calculation not allowed for this datapoint"; return out
    missing = [x for x in num + den if not component_in_quote(x, res.get("quote") or "")]
    if missing: out["why"] = "calculation input not in quote: " + ", ".join(missing); return out
    out["ok"] = True
    return out


def normalise(value_as_printed: str, unit_as_printed: str, multiplier_as_printed: str, ind: dict):
    """-> (value_normalised, unit_normalised, gate_unit)

    value_normalised is in the CANONICAL unit (IDR, count, %, tCO2e, ...). Datapoints whose recording unit carries a
    scale word ('IDR million') are converted at export/import time with recording_scale(), never here.
    Order: (1) unit alias lookup, which carries its own scale; (2) the separate multiplier word, applied only when
    the unit itself carries no scale word; (3) gate = canonical unit matches the datapoint's allowed unit.
    Ratio / score / rate / hours datapoints: value as printed, gate not applied (None)."""
    allowed = [a for a in (ind.get("unit_allowed") or []) if a]
    ratio_like = bool(allowed) and all(_unit_key(a).startswith(UNCHECKED_PREFIXES) for a in allowed)
    v = parse_ratio(value_as_printed) if ratio_like else None
    if v is None:
        raw = (value_as_printed or "").strip()
        # ratio / score / rate datapoints: "1.000" or "0,970" is a decimal, never a thousand
        if ratio_like and re.fullmatch(r"\d{1,2}[.,]\d{3}", raw): v = float(raw.replace(",", "."))
        else: v = parse_number(value_as_printed)
    if v is None: return None, None, None
    key = _unit_key(unit_as_printed or "")
    canon, factor = canon_of(unit_as_printed)
    unit_has_scale = any(w in key for w in SCALE_WORDS)
    m = 1.0
    if not unit_has_scale:
        mw = _norm(multiplier_as_printed or "")
        if mw and mw not in ("none", "-", "n/a") and "full" not in mw:
            for k, f in MULT.items():
                if k in mw: m = f; break
    if allowed and all(_unit_key(a).startswith(UNCHECKED_PREFIXES) for a in allowed):
        return v, (unit_as_printed or "").strip() or allowed[0], None
    is_intensity = any("/" in a and any(x in _unit_key(a) for x in ("co2", "gj", "mwh", "ton")) for a in allowed)
    if is_intensity:
        gate = "/" in key and ("co2" in key or "gj" in key or "mwh" in key or not allowed)
        return v * m, (unit_as_printed or "").strip(), gate
    allowed_canon = {canon_of(a)[0] for a in allowed} - {None}
    if canon is None:
        gate = (not allowed) or any(_norm(a) == key for a in allowed) or (not key and len(allowed_canon) == 1)
        if not key and len(allowed_canon) == 1:        # unit not printed (e.g. a headcount column): assume the datapoint's unit
            return v * m, next(iter(allowed_canon)), None
        # headcount datapoints: any people word the list does not know (pegawai, participants, personnel, volunteers) is a count.
        # A percentage, a currency or hours is a known unit and still fails above.
        if allowed_canon == {"count"} and not re.search(r"[%\d]", key) and not re.search(r"\b(rp|idr|usd|rupiah|dollar)\b", key):
            return v * m, "count", None
        return v * m, (unit_as_printed or "").strip(), gate
    gate = (not allowed) or canon in allowed_canon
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


# "All employees are enrolled in BPJS" -> 100, where the methodology says to record 100 for such a statement.
ALL_PHRASE = re.compile(r"\b(all|every|each|seluruh|semua|setiap)\s+(?:[\w&'’-]+\s+){0,2}?(employees?|workers?|staff|personnel|karyawan|pekerja|pegawai|insan)\b", re.I)
PROGRAMME = {"J07": re.compile(r"bpjs|jamsostek|social security|jaminan sosial", re.I),
             "P02": re.compile(r"performance|kinerja|appraisal|penilaian|evaluat|review", re.I)}


def stated_all(ind: dict, value_as_printed, quote: str) -> bool:
    """True when the value is 100, the datapoint's rule says to record 100 for an 'all employees' statement, and the quote says
    'all employees' with the programme named within 100 characters of it."""
    iid = ind.get("indicator_id")
    if iid not in PROGRAMME or "record 100" not in (ind.get("scoring_rule") or "").lower(): return False
    if parse_number(value_as_printed) != 100: return False
    q = re.sub(r"\s+", " ", quote or "")
    return any(PROGRAMME[iid].search(q[max(0, m.start() - 100): m.end() + 100]) for m in ALL_PHRASE.finditer(q))


def quote_lines_on_page(quote: str, *texts: str) -> bool:
    """The quote may hold several lines (rows of a table). Each line must be on the page, in the raw text or in the table view."""
    if not quote or len(_squash(quote)) < 8: return False
    pages = [_squash(t) for t in texts if t]
    segs = [x for x in (_squash(l) for l in quote.split("\n")) if x]
    if _squash(quote) and any(_squash(quote) in p for p in pages): return True
    return bool(segs) and all(len(x) >= 3 and any(x in p for p in pages) for x in segs)


def period_matches(period_as_printed: str, fy: int) -> bool:
    if not period_as_printed: return False
    return str(fy) in period_as_printed


# ---------------------------------------------------------------------------
# Page kind: which pages are never extraction sources
# ---------------------------------------------------------------------------
_GRI_CODE = re.compile(r"\bGRI\s*\d{1,3}-\d{1,2}\b", re.I)
_LEADER = re.compile(r"(\.{4,}|…{2,})\s*\d{1,3}\b")
_PAGE_REF = re.compile(r"(?<![\d.,])\b\d{1,3}(\s*[-–]\s*\d{1,3})?\b(?![\d.,%])")
_YEAR = re.compile(r"\b(19|20)\d\d\b")


def page_kind(text: str) -> str:
    """body | toc | index | glossary | form | blank. Conservative: a page is 'index' only when it has the signature of a
    content index (a page-number column: 'Halaman'/'Hal'/'Page' plus many bare page references and no units or money),
    so a profile page with GRI/OJK tags in the margin stays 'body'."""
    if not text or len(text.strip()) < 40: return "blank"
    low = _norm(text)
    words = text.split(); n_words = max(1, len(words))
    if _LEADER.search(text) and len(_LEADER.findall(text)) >= 8: return "toc"
    if "daftar isi" in low[:600] or "table of contents" in low[:600]: return "toc"
    has_page_col = bool(re.search(r"\b(halaman|hal\.?|page|pages)\b", low))
    index_word = bool(re.search(r"\b(indeks|index|referensi|cross-reference|content index)\b", low))
    refs = len(_PAGE_REF.findall(text)) - len(_YEAR.findall(text))
    decimals = len(re.findall(r"\d+[.,]\d+", text))
    money = low.count("rp") + low.count("idr") + low.count("usd")
    pct = text.count("%")
    gri = len(_GRI_CODE.findall(text))
    if has_page_col and refs >= 15 and refs / n_words > 0.08 and money <= 2 and pct <= 2 and decimals <= 3 and (index_word or refs / n_words > 0.15):
        return "index"
    if gri >= 20 and gri / n_words > 0.05: return "index"
    if ("glosarium" in low[:600] or "glossary" in low[:600] or "daftar istilah" in low[:600] or "daftar singkatan" in low[:600]) and n_words > 80:
        return "glossary"
    if ("umpan balik" in low or "feedback" in low) and n_words < 200 and re.search(r"\b(nama|name)\b", low) and re.search(r"\b(email|e-mail|alamat|address)\b", low):
        return "form"
    return "body"


def table_score(text: str) -> float:
    """0..1 how table-like a page is: share of numeric tokens plus year headers. Used to rank candidate pages."""
    toks = text.split()
    if not toks: return 0.0
    nums = sum(1 for x in toks if re.fullmatch(r"[\d.,%()-]+", x) and re.search(r"\d", x))
    years = len(set(re.findall(r"\b20[12]\d\b", text)))
    s = min(1.0, nums / len(toks) * 3) * 0.7 + min(years, 3) / 3 * 0.3
    return round(s, 3)
