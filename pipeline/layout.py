"""Table view of a page and the year-column check.

layout_text(page)   the page's words placed on a character grid, so table rows stay rows and a header sits above its column.
                    Built only for pages that carry table-like rows; prose is still read from the reading-order text.
year_of_value(...)  which year header a printed value sits under, decided by position on that grid (two-level headers included).
"""
import re, statistics

NUM = re.compile(r"\d[\d.,]*\d|\d")
YEAR = re.compile(r"(?<![\d.,/])(?:FY\s?)?(20[1-3]\d)(?![\d.,]*\d)")
RANGE = re.compile(r"20[1-3]\d\s*[-–—/]\s*20[1-3]\d")


def _digits(x) -> str:
    return re.sub(r"\D", "", str(x or ""))


def layout_text(page, drop_rects=(), max_cols=260):
    """Words of a PyMuPDF page on a character grid. `drop_rects`: boxes of blocks to leave out (other-language prose, margins).
    Returns '' when the page has no words."""
    inside = lambda w: any(r[0] - 1 <= (w[0] + w[2]) / 2 <= r[2] + 1 and r[1] - 1 <= (w[1] + w[3]) / 2 <= r[3] + 1 for r in drop_rects)
    words = [w for w in page.get_text("words") if w[4].strip() and not inside(w)]
    if not words: return ""
    heights = [w[3] - w[1] for w in words]
    h = statistics.median(heights) or 8.0
    cws = [(w[2] - w[0]) / len(w[4]) for w in words if len(w[4]) >= 2 and w[2] > w[0]]
    cw = (statistics.median(cws) if cws else 4.5) or 4.5
    width = page.rect.width or 600.0
    cw = max(cw, width / max_cols)                       # never wider than max_cols characters
    words.sort(key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    lines, cur, cy = [], [], None
    for w in words:
        yc = (w[1] + w[3]) / 2
        if cy is None or abs(yc - cy) <= 0.45 * h:
            cur.append(w); cy = yc if cy is None else (cy * (len(cur) - 1) + yc) / len(cur)
        else:
            lines.append((cy, cur)); cur, cy = [w], yc
    if cur: lines.append((cy, cur))
    out, prev_y = [], None
    for y, ws in lines:
        ws.sort(key=lambda w: w[0])
        s = ""
        for w in ws:
            col = int(round(w[0] / cw))
            if s and col <= len(s): col = len(s) + 1     # never glue two words together
            s += " " * (col - len(s)) + w[4]
        if prev_y is not None and y - prev_y > 2.6 * h: out.append("")
        out.append(s.rstrip()); prev_y = y
    return "\n".join(out)


def table_like(layout: str) -> bool:
    """A page gets a table view when at least three of its lines carry two or more separate numbers."""
    n = 0
    for line in layout.splitlines():
        if len(NUM.findall(line)) >= 2 and len(re.findall(r"[A-Za-z]{3,}", line)) <= 5: n += 1
        if n >= 3: return True
    return False


def _squash(s: str) -> str:
    return re.sub(r"[\s\-–—]+", "", s or "").lower()


DATES = re.compile(r"\b\d{1,2}\s+(?:jan|feb|mar|apr|mei|may|jun|jul|agu|aug|sep|okt|oct|nov|des|dec)[a-z]*\.?", re.I)
REFS = re.compile(r"\[[^\]]{1,40}\]|\([^)]{0,12}\d[^)]{0,12}\)")          # [GRI 2-7], [IDX S-03], (S-01)


def _year_line(line: str):
    """'header' + [(year, centre)] when the line is a clean row of year headers; 'title' + [...] when it is a caption that ends
    with a single year; 'other' when it carries a year in any other way (a range, or years mixed with data); None when no year."""
    ys = [(int(m.group(1)), (m.start(1) + m.end(1)) / 2) for m in YEAR.finditer(line)]
    if not ys: return None, []
    bare = REFS.sub(" ", line)
    if RANGE.search(bare): return "other", []
    words = len(re.findall(r"[A-Za-z]{3,}", bare))
    others = [t for t in NUM.findall(DATES.sub(" ", bare)) if not re.fullmatch(r"20[1-3]\d", t)]
    if not others and words <= 6: return "header", ys
    if not others and len({y for y, _ in ys}) == 1 and re.search(r"20[1-3]\d\W*$", bare.strip()): return "title", ys
    return "other", []


CELL = re.compile(r"\d[\d.,]*\d|\d|(?<=\s)[-–—](?=\s|$)")     # a number, or a lone dash standing for an empty cell


def _assign(line: str, c: float, headers):
    """Year for the cell centred at `c` on `line`, given [(year, centre)] headers.
    (year, strong): strong = the row's cells split into equal groups under the headers, or every header is the same year."""
    hs = sorted(headers, key=lambda t: t[1]); k = len(hs)
    if len({y for y, _ in hs}) == 1: return hs[0][0], True
    gaps = [b[1] - a[1] for a, b in zip(hs, hs[1:])]
    spacing = statistics.median(gaps) or 1
    cells = [(m.start() + m.end()) / 2 for m in CELL.finditer(line)]
    # 1. by order: the row's cells split into equal groups, one group per year header, with a steady offset from the headers
    for cand in (cells, [x for x in cells if x >= hs[0][1] - 0.75 * spacing]):      # second try: drop numeric row labels on the left
        n = len(cand)
        if n >= k and n % k == 0 and c in cand:
            m = n // k
            offs = [sum(cand[g * m:(g + 1) * m]) / m - hs[g][1] for g in range(k)]
            if max(offs) - min(offs) <= 0.5 * spacing:
                return hs[cand.index(c) // m][0], True
    # 2. by distance to the nearest header: weak evidence, and none at all when two headers are about equally near
    ranked = sorted(hs, key=lambda t: abs(t[1] - c))
    if ranked[0][0] != ranked[1][0] and (abs(ranked[1][1] - c) - abs(ranked[0][1] - c)) < 0.3 * spacing: return None, False
    return ranked[0][0], False


def year_of_value(layout: str, value, quote: str, max_up: int = 40):
    """Year header the value sits under, by position on the table view. Returns (year or None, how, strong).
    strong=True means the position is firm enough to overrule the model's own year label. None = the table view cannot say:
    no table view, value not located, the row is prose, no clean year header above it, or another table starts in between."""
    d = _digits(value)
    if not layout or not d: return None, "no table view", False
    lines = layout.split("\n")
    qls = [q for q in (_squash(x) for x in (quote or "").split("\n")) if q]
    whole = _squash(quote)
    def matches(ls):
        if not ls: return False
        for q in qls + [whole]:
            if ls == q or q in ls or (len(ls) >= 6 and ls in q) or (len(q) >= 12 and (q[:12] in ls or q[-12:] in ls)): return True
        return False
    alpha = lambda l: len(re.findall(r"[A-Za-z]{3,}", REFS.sub(" ", l)))
    ncells = lambda l: len(CELL.findall(REFS.sub(" ", l)))
    found = []
    for r, line in enumerate(lines):
        if not matches(_squash(line)): continue
        for m in NUM.finditer(line):
            if _digits(m.group()) == d: found.append((r, (m.start() + m.end()) / 2))
    if not found: return None, "value not located in the table view", False
    results = set()
    for r, c in found:
        if alpha(lines[r]) > 8: return None, "the value is in a sentence, not a table row", False
        first = re.match(r"\s*(?:FY\s?)?(20[1-3]\d)\b", lines[r])
        if first and ncells(lines[r]) >= 2:               # rows are years
            results.add((int(first.group(1)), "row label", True)); continue
        y = None; header_text = False; crossed = False
        cm = CELL.search(REFS.sub(lambda m: " " * len(m.group()), lines[r]))
        first_col = cm.start() if cm else 0
        for up in range(r - 1, max(-1, r - max_up - 1), -1):
            l = lines[up]
            if not l.strip(): continue
            kind, ys = _year_line(l)
            if kind is None:
                # going up: this table's rows, then its header text; data rows above that header text belong to another table
                if ncells(l) >= 2: crossed = crossed or header_text
                elif alpha(l) >= 3 and ncells(l) == 0 and len(l.rstrip()) > first_col: header_text = True
                continue
            if kind == "other": return None, "no clean year header above the value", False
            if crossed: return None, "another table starts between the year header and the value", False
            if kind == "title": y, how, strong = ys[0][0], "table title", ncells(lines[r]) >= 2
            else:
                y, strong = _assign(lines[r], c, ys); how = "column header"
                if y is None: return None, "between two year headers", False
            break
        if y is None: return None, "no year header above the value", False
        results.add((y, how, strong))
    if len({y for y, _, _ in results}) != 1: return None, "value appears under more than one year", False
    y = next(iter(results))[0]
    return y, next(h for yy, h, _ in results), all(st for _, _, st in results)
