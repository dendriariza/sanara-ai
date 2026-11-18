"""Climate and Emissions: what differs from Green Project Financing in the pilot pipeline (gpf_run.py --dataset ce).

Only four things differ: the instructions given with each page, how units are brought to the datapoint's unit, which pages are
worth reading for policy statements, and the arithmetic checks. Reading, comparing the two readings, the on-page gates and the
choice of a primary figure are shared code in gpf_run.py.
"""
import itertools, re

# keywords too common in a coal miner's report to say anything about one page
GENERIC = {"solar", "diesel", "direksi", "dewan komisaris", "komite", "committee", "governance", "segmen", "skenario", "independent",
           "methodology", "metodologi", "oversight", "pengawasan", "boundary", "batasan", "ruang lingkup", "subsidiaries", "entitas anak",
           "2050", "1.5", "baseline", "resilience", "banjir", "flood", "downstream", "per ton", "total emisi", "total emissions"}

# a page with two or more of these is read for statements even when it carries no table
POLICY_WORDS = ["net zero", "net-zero", "nze", "emission reduction target", "target penurunan emisi", "decarboni", "dekarbonisasi", "scenario analysis",
                "analisis skenario", "internal carbon price", "harga karbon", "carbon pricing", "tcfd", "ifrs s2", "physical risk", "risiko fisik",
                "transition risk", "risiko transisi", "business as usual", "base year", "tahun dasar", "ptbae", "batas atas emisi", "carbon credit",
                "kredit karbon", "ghg protocol", "iso 14064", "limited assurance", "operational control"]


# a single sentence can carry a datapoint on a page with no other keyword: a page matching any of these is read
_N = r"\d[\d.,]*"
STRONG = [re.compile(x, re.I | re.S) for x in (
    rf"(produksi|production|penjualan|sales)[^.]{{0,90}}{_N}\s*(juta|million)\s*(ton|mt)\b",
    rf"(cadangan|reserves)[^.]{{0,90}}{_N}\s*(miliar|billion|juta|million)\s*ton",
    rf"(overburden|tanah penutup|stripping ratio|nisbah kupas)[^.]{{0,90}}{_N}",
    r"(parent entity|entitas induk)[^.]{0,200}(report|laporan)|(report|laporan)[^.]{0,200}(parent entity|entitas induk)",
    r"(board|dewan komisaris|direksi|komite|committee)[^.]{0,160}(climate|iklim)",
    r"assurance statement|pernyataan penjaminan|independent assurance|limited assurance",
    rf"{_N}\s*(mwp|kwp)\b", rf"(pltu|coal-fired|steam power)[^.]{{0,90}}{_N}\s*mw\b",
    r"(ghg protocol|iso 14064|ipcc)[^.]{0,160}(emis|emission)", r"(non-coal|non batu ?bara)[^.]{0,120}%")]


# Scope 3 is printed in nested tables (directors only; directors and senior staff; everyone): the widest table on a page is the total
WIDEST = {"EM05"}


def skip_page(raw, page, total):
    """Contents pages at the front and standards index pages at the back name every topic and carry no figures of their own."""
    raw = raw or ""
    big = len(re.findall(r"\b\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?\b|\b\d+[.,]\d+\b", raw))
    small = len(re.findall(r"(?<![\d.,])\d{1,3}(?![\d.,%])", raw))
    if page <= 12 and big <= 2 and small >= 15: return True
    index = re.search(r"content index|indeks|cross.?reference|referensi silang|alignment of|keselarasan|kesesuaian", raw, re.I)
    return bool(page > 0.85 * total and index and big <= 2 and not re.search(r"assurance|penjaminan", raw, re.I))


def route(dp, unit):
    """Intensity per tonne and per revenue are two datapoints that pages print side by side; the printed unit decides which one a figure is."""
    u = (unit or "").lower()
    per_rev = bool(re.search(r"rp|idr|usd|rupiah|revenue|pendapatan", u)); per_ton = bool(re.search(r"/\s*ton|per\s*ton", u))
    pair = {"EM11": "EM12", "EM12": "EM11", "EN04": "EN07", "EN07": "EN04"}
    if dp in ("EM11", "EN04") and per_rev: return pair[dp]
    if dp in ("EM12", "EN07") and per_ton and not per_rev: return pair[dp]
    return dp


def system(gpf_system):
    """The page instructions: the shared transcription rules, with the bond lists switched off and the points that matter for
    emissions tables added."""
    head, rest = gpf_system.split("\n", 1)
    lists123, tail = rest.split("4. instruments.", 1)
    rules = tail.split("Rules for all six", 1)[1]
    return ("You read ONE page of an Indonesian coal mining company's annual or sustainability report for a dataset on greenhouse gas emissions, "
            "energy use and climate targets.\n" + lists123 +
            "4. instruments, 5. allocations, 6. impacts. Not used for this dataset. Always return these three lists empty.\n\n"
            "Points specific to this dataset\n"
            "- Many pages print each line in Indonesian and in English. Give each row once. Write labels in English when the page prints an\n"
            "  English label; otherwise translate the Indonesian label into English. Quotes are copied word for word from the page, from the\n"
            "  English text when the page has it.\n"
            "- Answers to text datapoints (lists, names, descriptions) are written in English.\n"
            "- Figures use Indonesian separators on many pages: 1.047.895 is one million and 0,0246 is a decimal. Copy them as printed.\n"
            "- When a table runs the YEARS DOWN THE ROWS and the measures across the columns, turn it: return one row per measure and one\n"
            "  column per year, with the measure's unit in rows[].unit. Where the same measure is then printed for several fuels or sites,\n"
            "  put the fuel or site in the label (\"B40 diesel - Emissions\").\n"
            "- When one year has two value columns (for example GJ and tCO2e), name both in the column header: \"2025 (GJ)\", \"2025 (tCO2e)\".\n"
            "- Catalogue datapoints are company-level figures. In a table for one mine, port, unit or subsidiary every row gets\n"
            "  datapoint_id null, even when a label matches a datapoint; such a table may be skipped. If you do transcribe it, put the\n"
            "  site name in the table title.\n"
            "- Emissions pages often print several different totals. Map a row to a datapoint only when it is that datapoint as the catalogue\n"
            "  defines it; map nothing twice on one page unless the page really prints the same datapoint twice.\n\n"
            "Rules for all six" + rules)


# ------------------------------------------------------------------------------------------------ units
WORD = {"trillion": 1e12, "triliun": 1e12, "billion": 1e9, "miliar": 1e9, "milyar": 1e9, "million": 1e6, "juta": 1e6, "thousand": 1e3, "ribu": 1e3}
SI = {"k": 1e3, "m": 1e6, "g": 1e9, "t": 1e12, "p": 1e15}


def unit_factor(u):
    """(family, factor to the family's base unit) for a printed or wanted unit; (None, None) for ratios, percentages and unknown units.
    Families are never converted into one another: kWh stays electricity and GJ stays energy, as printed."""
    raw = (u or "").strip(); low = raw.lower()
    if not low or "/" in low or " per " in low or "%" in low: return None, None
    f = next((k for w, k in WORD.items() if re.search(rf"\b{w}\b", low)), 1.0)
    m = re.search(r"\b([kmg])?t\s*co\s*2", low) or re.search(r"\b(?:ton|tons|tonne|tonnes)\s*co\s*2", low)
    if m or "co2" in low or "co₂" in low:
        pre = m.group(1) if m and m.lastindex else None
        return "co2", f * (SI[pre] if pre else 1.0)
    m = re.search(r"\b([kmgtp])j\b", low)
    if m: return "joule", f * SI[m.group(1)]
    for w, k in (("megajoule", 1e6), ("gigajoule", 1e9), ("terajoule", 1e12), ("petajoule", 1e15)):
        if w in low: return "joule", f * k
    m = re.search(r"\b([kmgt])wh\b", low)
    if m: return "wh", f * SI[m.group(1)]
    m = re.search(r"\b([kmg])wp\b", low)
    if m: return "wp", f * SI[m.group(1)]
    m = re.search(r"\b([kmg])w\b", low)
    if m: return "watt", f * SI[m.group(1)]
    if re.search(r"kilolit|\bkl\b", low): return "litre", f * 1e3
    if re.search(r"\blit(?:er|re)s?\b", low): return "litre", f
    if "bcm" in low: return "bcm", f
    if re.search(r"\b(?:idr|rp|rupiah)\b|\brp\.", low): return "idr", f
    if re.search(r"\busd\b|us\$", low): return "usd", f
    if re.search(r"\bMt\b", raw): return "tonne", f * 1e6                    # "Mt" is million tonnes; "MT" is metric tonnes
    if re.search(r"\bkt\b", low): return "tonne", f * 1e3
    if re.search(r"\b(?:ton|tons|tonne|tonnes|mt)\b", low): return "tonne", f
    return None, None


def to_unit(value, printed_unit, want_unit):
    """The value in the datapoint's unit when both units belong to one family (tonnes and million tonnes; kWh and MWh); otherwise as printed."""
    if value is None: return None
    pf, pk = unit_factor(printed_unit); wf, wk = unit_factor(want_unit)
    if pf is None or pf != wf: return value
    return value * pk / wk


def ukind(unit, raw):
    """'pct', 'money' or None. Only these two are used to tell apart columns printed side by side."""
    u = (unit or "").lower()
    if "%" in (raw or "") or "%" in u or "percent" in u or "persen" in u: return "pct"
    if re.search(r"\b(idr|rp|usd)\b|rupiah", u) and "/" not in u and " per " not in u: return "money"
    return None


# ------------------------------------------------------------------------------------------------ checks
def alts_first(alts): return tuple(a[0] for a in alts)


def run_checks(G, rows, years):
    """C1  Scope 1 + Scope 2 against the printed Scope 1 and 2 total
       C2  Scope 1 + land-use change against the printed second total
       C6  the printed intensity per tonne against Scope 1 and 2 divided by production (a difference is a fact about the
           numerator or boundary the company used, not an error by itself)
       C3, C4  shared: one figure printed with different values; a figure restated by a later report"""
    prim = lambda dp, y: (rows.get((dp, y)) or {}).get("primary")
    fam = lambda p: unit_factor(p["unit"])[0]
    out = []
    for y in years:
        for cid, name, parts, tot in (("C1", "Scope 1 plus Scope 2 equals the printed Scope 1 and 2 total", ["EM01", "EM02"], "EM04"),
                                      ("C2", "Scope 1 plus land-use change equals the printed second total", ["EM01", "EM08"], "EM09")):
            ps = [prim(p, y) for p in parts]; t = prim(tot, y)
            if not t or not all(ps) or any(x["norm"] is None for x in ps + [t]): continue
            if any(fam(x) not in ("co2", None) for x in ps + [t]): continue
            # every printed figure is rounded and Scope 1 is itself a sum of rounded rows: half a unit of the coarsest figure, per figure
            room = max(0.5, (len(ps) + 1) * max(G.step(x) for x in ps + [t]) / 2)
            # a part printed with two values on neighbouring pages: the total may tie with the other print
            alts = [[(x["norm"], None)] + [(to_unit(o["value"], o["unit"], "tCO2e"), o["refs"][0]) for o in rows[(p, y)]["others"] if o["kind"] == "conflict"] for p, x in zip(parts, ps)]
            best = None
            for combo in itertools.product(*alts):
                diff = sum(v for v, _ in combo) - t["norm"]
                if best is None or abs(diff) < abs(best[0]): best = (diff, combo)
                if abs(sum(v for v, _ in alts_first(alts)) - t["norm"]) <= room + 1e-6: best = (sum(v for v, _ in alts_first(alts)) - t["norm"], alts_first(alts)); break
            diff, combo = best; s_ = sum(v for v, _ in combo); used = [r for _, r in combo if r]
            out.append({"id": cid, "name": name, "year": y, "ok": abs(diff) <= room + 1e-6,
                        "detail": f"parts {s_:,.0f}; printed {t['norm']:,.0f}; difference {diff:,.0f}" + (" (within rounding)" if 0.5 <= abs(diff) <= room else "")
                                  + (f"; ties using the figure printed on {', '.join(used)}" if used and abs(diff) <= room + 1e-6 else ""),
                        "cells": parts + [tot]})
        e, p, i = prim("EM04", y), prim("OP01", y), prim("EM11", y)
        if e and p and i and all(x["norm"] for x in (e, p, i)) and fam(p) == "tonne" and fam(e) in ("co2", None):
            calc = e["norm"] / (p["norm"] * 1e6); st = G.step(i)
            out.append({"id": "C6", "name": "Printed intensity per tonne equals Scope 1 and 2 divided by production", "year": y, "ok": abs(calc - i["norm"]) <= st / 2 + 1e-12,
                        "detail": f"printed {G.shown(i['raw'], i['unit'])}; Scope 1 and 2 ({e['norm']:,.0f} tCO2e) divided by production ({p['norm']:,.2f} million tonnes) = {calc:.4f} tCO2e per tonne",
                        "cells": ["EM11", "EM04", "OP01"]})
    return out + G.consistency_checks(rows)
