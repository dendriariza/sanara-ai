"""Climate and Emissions: the datapoint definitions and the PTBA pilot figures as a review workbook.

Built from definitions.json and the stored pilot runs, so the workbook never drifts from what the pipeline uses.

  PYTHONPATH=<stubs if needed> python3 taxonomy/climate-emissions/build_workbook.py
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))
import gpf_run as G                                                    # noqa: E402
from openpyxl import Workbook                                          # noqa: E402
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side  # noqa: E402
from openpyxl.worksheet.datavalidation import DataValidation           # noqa: E402
from openpyxl.formatting.rule import FormulaRule                       # noqa: E402
from openpyxl.utils import get_column_letter as L                      # noqa: E402

G.use_dataset("ce")
spec = json.loads(G.DEFS.read_text()); TICKER = "PTBA"
company = json.loads(G.COMPANIES.read_text())[TICKER]
result, docs, inst, alloc, imp, prim, dmap, ctx = G.assemble(G.latest_payloads()[TICKER], spec)
rows, top = ctx["rows"], ctx["top"]
YEARS = list(range(top, 2019, -1))
DOCS = {k: v for k, v in company["documents"].items()}

F = "Arial"
HDR = PatternFill("solid", fgColor="0F2A2C"); YEL = PatternFill("solid", fgColor="FFFF00"); SOFT = PatternFill("solid", fgColor="F3F5EE")
thin = Side(style="thin", color="C9CFC2"); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
BLUE, GREEN, BLACK = "0000FF", "008000", "000000"


def hdr(ws, row, cols):
    for c, t in enumerate(cols, 1):
        x = ws.cell(row=row, column=c, value=t); x.font = Font(name=F, bold=True, color="FFFFFF", size=10); x.fill = HDR
        x.alignment = Alignment(wrap_text=True, vertical="center"); x.border = BOX


def put(ws, row, col, v, bold=False, color=BLACK, fill=None, fmt=None, italic=False, size=10):
    x = ws.cell(row=row, column=col, value=v); x.font = Font(name=F, bold=bold, color=color, size=size, italic=italic)
    x.alignment = Alignment(wrap_text=True, vertical="top"); x.border = BOX
    if fill: x.fill = fill
    if fmt: x.number_format = fmt
    return x


def widths(ws, w):
    for i, x in enumerate(w, 1): ws.column_dimensions[L(i)].width = x


def fmt_for(v): return "#,##0" if abs(v) >= 1000 else "#,##0.00" if abs(v) >= 1 else "0.0000"


STM = {r["id"]: r for b in result["blocks"] for r in b["rows"]}
NUM = [d for d in spec["datapoints"] if d["type"] == "Number" and d["unit"] != "Year"]
TXT = [d for d in spec["datapoints"] if d not in NUM]


def status(d):
    """Read / Held / Not located, with where and what, from the pilot."""
    r = STM[d["id"]]
    if "statement" in r:
        st = r.get("statement")
        if not st: return "Not located", "", ""
        if st["state"] != "ok": return "Held (read once only)", "", ""
        return "Read", st["ref"], st["answer"]
    ok = [y for y in sorted(r.get("years") or {}, reverse=True) if r["years"][y]["state"] == "ok"]
    if ok:
        c = r["years"][ok[0]]; return "Read", c["ref"], f"{c['value']} {c['unit']}".strip() + f" ({ok[0]})"
    return ("Held (readings differ or read once only)" if r.get("years") else "Not located"), "", ""


wb = Workbook()
# ------------------------------------------------------------------------------------------------ READ ME
ws = wb.active; ws.title = "READ ME"
runs = result["runs"]; cost = sum(r["cost"] for r in runs); pages = sum(r["pagesRead"] for r in runs)
n_read = sum(status(d)[0] == "Read" for d in spec["datapoints"])
lines = [
    ("SANARA Intelligence · Climate and Emissions dataset (coal mining) · datapoint definitions", True),
    (f"Draft v{spec['version']} · 18 November 2026 · pilot company: Bukit Asam (PTBA) · window: 2020 to 2025", False), ("", False),
    ("What this file is", True),
    (f"The {len(spec['datapoints'])} datapoints the pilot pipeline looks for, with the rule for recording each one, and what the pilot found for PTBA. "
     "Nothing here has been reviewed by a person. Use the DATAPOINTS sheet to mark each definition Keep, Change or Drop.", False), ("", False),
    ("What was read", True),
    (f"{len(runs)} reports, {pages} pages, USD {cost:.2f}: " + "; ".join(f"{DOCS[r['label']][0]} ({r['pagesRead']} pages)" for r in runs) + ". Each page is read twice, once from its text and once from its image; a figure counts only where both readings agree and the figure is found on the page.", False),
    (f"Result: {n_read} of {len(spec['datapoints'])} datapoints read. Emissions and energy cover 2022 to 2025; sales volume goes back to 2020. The 2023 and 2022 reports have not been read (no link found), so 2020 and 2021 emissions are missing.", False), ("", False),
    ("Recording rules that apply to every datapoint", True),
    ("1. Record the figure and its unit exactly as printed. PILOT DATA shows the same figure brought to the datapoint's unit (tonnes to million tonnes, kWh to MWh). Energy units are never converted into one another.", False),
    ("2. Company-level figures only. A table for one mine, port, unit or subsidiary is not a datapoint.", False),
    ("3. Never calculate a datapoint. Totals, intensities and shares are recorded only where the report prints them.", False),
    ("4. When two pages of one report print different values, the first in table order is kept and the other is listed (printed two ways).", False),
    ("5. When a later report prints a different figure for an earlier year, the later report's figure is kept and the earlier one listed.", False),
    ("6. Scope 3 printed in nested tables (directors only, then all employees): only the widest table is the Scope 3 total.", False),
    ("7. Indonesian-only text is translated into English; quotes stay as printed.", False), ("", False),
    ("Sheets", True),
    ("DATAPOINTS (definitions and your decision) · PILOT DATA (figures by year, with pages) · STATEMENTS (text answers with the quoted sentence) · CHECKS (formulas on the pilot data, and the sold-coal estimate with its factor as an input) · SOURCES", False), ("", False),
    ("Colour legend", True),
    ("Blue text on yellow: a figure typed from a source (an input), or a cell for you to fill in. Black: a formula. Green: a formula that reads another sheet.", False), ("", False),
    ("Open points", True),
    ("EM05 (Scope 3): the 2024 report's all-employees table was not mapped by the reader; the 2022 figure (149.93) is the widest table read for that year and covers a narrower group than later years.", False),
    ("TR05 (reduction claimed), 2024: the 2024 report prints 305,523; the 2025 report prints 321,567 marked as restated (p. 178) and 325.3291 on p. 13. Only one reading caught the restated figure, so 305,523 is shown.", False),
    ("EN03 (electricity), 2025: held. The highlights page prints the kWh figure with the unit label 'Kiloliter'.", False),
    ("CHECKS block 2, 2024: the difference of -44 comes from Scope 1 being printed two ways in the 2025 report (959,697.45 on p. 169; 959,741 on p. 170). The second total ties with the p. 170 figure.", False),
    ("The boundary and base-year consistency check proposed in the design is not built.", False),
]
for i, (t, b) in enumerate(lines, 1):
    c = ws.cell(row=i, column=1, value=t); c.font = Font(name=F, bold=b, size=14 if i == 1 else 10); c.alignment = Alignment(wrap_text=True, vertical="top")
ws.column_dimensions["A"].width = 130

# ------------------------------------------------------------------------------------------------ DATAPOINTS
ws = wb.create_sheet("DATAPOINTS")
hdr(ws, 1, ["Datapoint ID", "Block", "Datapoint", "Definition", "How to Score / Record", "Result Type", "Unit of Measurement", "Allowed Values", "Scope",
            "Search Keywords (ID / EN)", "Pilot status (PTBA)", "Seen at", "Latest value read (as printed)", "Your decision", "Your comment"])
r = 2
for d in spec["datapoints"]:
    st, ref, val = status(d)
    for c, v in enumerate([d["id"], f"{d['block']}. {d['blockName']}", d["name"], d["definition"], d["rule"], d["type"], d["unit"], d["allowed"], d["scope"], "; ".join(d["keywords"]), st, ref, val], 1):
        put(ws, r, c, v, bold=(c == 1))
    put(ws, r, 14, "Keep", color=BLUE, fill=YEL); put(ws, r, 15, None, color=BLUE, fill=YEL); r += 1
END = r - 1
dv = DataValidation(type="list", formula1='"Keep,Change,Drop"', allow_blank=True); ws.add_data_validation(dv); dv.add(f"N2:N{END}")
for word, colr in (("Drop", "F4CCCC"), ("Change", "FCE5CD")): ws.conditional_formatting.add(f"N2:N{END}", FormulaRule(formula=[f'$N2="{word}"'], fill=PatternFill("solid", fgColor=colr)))
ws.conditional_formatting.add(f"K2:K{END}", FormulaRule(formula=['LEFT($K2,3)="Not"'], fill=PatternFill("solid", fgColor="FCE5CD")))
ws.conditional_formatting.add(f"K2:K{END}", FormulaRule(formula=['LEFT($K2,4)="Held"'], fill=PatternFill("solid", fgColor="FFF2CC")))
ws.conditional_formatting.add(f"K2:K{END}", FormulaRule(formula=['$K2="Read"'], fill=PatternFill("solid", fgColor="D9EAD3")))
widths(ws, [10, 22, 30, 46, 64, 10, 16, 18, 10, 36, 16, 16, 34, 12, 34]); ws.freeze_panes = "D2"; ws.auto_filter.ref = f"A1:O{END}"
s = END + 2
put(ws, s, 3, "Counts (formulas)", bold=True)
for k, (lab, f) in enumerate([("Datapoints in this draft", f"=COUNTA(A2:A{END})"), ("Read in the pilot", f'=COUNTIF(K2:K{END},"Read")'), ("Held", f'=COUNTIF(K2:K{END},"Held*")'),
                              ("Not located", f'=COUNTIF(K2:K{END},"Not*")'), ("Marked Change or Drop", f'=COUNTIF(N2:N{END},"Change")+COUNTIF(N2:N{END},"Drop")')], 1):
    put(ws, s + k, 3, lab); put(ws, s + k, 4, f)

# ------------------------------------------------------------------------------------------------ PILOT DATA
pd_ = wb.create_sheet("PILOT DATA")
hdr(pd_, 1, ["Ref", "Datapoint", "Unit"] + [str(y) for y in YEARS] + ["Pages", "As printed (latest year read)", "Note"])
ROW = {}; r = 2
for d in NUM:
    put(pd_, r, 1, d["id"], bold=True); put(pd_, r, 2, d["name"]); put(pd_, r, 3, d["unit"])
    refs, notes, printed = [], [], ""
    for k, y in enumerate(YEARS):
        cell = (STM[d["id"]].get("years") or {}).get(str(y)); p = (rows.get((d["id"], y)) or {}).get("primary")
        if cell and cell["state"] == "ok" and p and p.get("norm") is not None and not p.get("dash") and not re.search(r"[A-Za-z]", cell["value"]):
            put(pd_, r, 4 + k, p["norm"], color=BLUE, fill=YEL, fmt=fmt_for(p["norm"]))
        else:
            put(pd_, r, 4 + k, None)
            if cell and cell["state"] == "ok": notes.append(f"{y}: printed as '{cell['value']} {cell['unit']}'".strip())
            elif cell: notes.append(f"{y}: held ({'; '.join(cell['why'])}); tried {'; '.join(cell['tried'])}")
        if cell and cell["state"] == "ok":
            if cell["ref"] not in refs: refs.append(cell["ref"])
            if not printed: printed = f"{cell['value']} {cell['unit']}".strip() + f" ({y})"
            for o in cell["others"]: notes.append(f"{y}: also {o}")
    put(pd_, r, 4 + len(YEARS), "; ".join(refs)); put(pd_, r, 5 + len(YEARS), printed); put(pd_, r, 6 + len(YEARS), " | ".join(notes))
    ROW[d["id"]] = r; r += 1
widths(pd_, [8, 40, 20] + [15] * len(YEARS) + [26, 30, 80]); pd_.freeze_panes = "D2"
COL = {y: L(4 + k) for k, y in enumerate(YEARS)}
def ref(dp, y): return f"'PILOT DATA'!{COL[y]}{ROW[dp]}"

# ------------------------------------------------------------------------------------------------ STATEMENTS
ss = wb.create_sheet("STATEMENTS")
hdr(ss, 1, ["Ref", "Datapoint", "Allowed values", "Answer", "Sentence it comes from (as printed)", "Page", "Also stated elsewhere"])
r = 2
for d in TXT:
    st = STM[d["id"]].get("statement") if "statement" in STM[d["id"]] else None
    if st is None and "years" in STM[d["id"]]:                                        # year-type datapoints are answered as a statement or a figure
        ok = [y for y in sorted(STM[d["id"]]["years"], reverse=True) if STM[d["id"]]["years"][y]["state"] == "ok"]
        st = {"state": "ok", "answer": STM[d["id"]]["years"][ok[0]]["value"], "quote": "", "ref": STM[d["id"]]["years"][ok[0]]["ref"], "more": []} if ok else None
    put(ss, r, 1, d["id"], bold=True); put(ss, r, 2, d["name"]); put(ss, r, 3, d["allowed"])
    if st and st["state"] == "ok":
        put(ss, r, 4, st["answer"], color=BLUE, fill=YEL); put(ss, r, 5, st.get("quote") or ""); put(ss, r, 6, st["ref"])
        put(ss, r, 7, "; ".join(f"{m['answer']} ({m['ref']})" for m in st.get("more") or []))
    else:
        put(ss, r, 4, "Held: read once only" if st else "Not located in the documents read", italic=True)
        for c in (5, 6, 7): put(ss, r, c, None)
    r += 1
widths(ss, [8, 36, 24, 50, 70, 16, 60]); ss.freeze_panes = "C2"

# ------------------------------------------------------------------------------------------------ CHECKS
ck = wb.create_sheet("CHECKS")
put(ck, 1, 1, "Checks on the pilot data. Every cell in the year columns is a formula reading PILOT DATA; blank inputs give a blank result.", bold=True)
hdr(ck, 3, ["Check", "Line", "Unit"] + [str(y) for y in YEARS])
def frm(expr, need):                                                    # blank unless every input is present
    return "=IF(OR(" + ",".join(f'{n}=""' for n in need) + '),"",' + expr + ")"
BLOCKS = [
    ("1. Scope 1 plus Scope 2 against the printed total", [
        ("Scope 1 + Scope 2", "tCO2e", lambda y: (f"{ref('EM01', y)}+{ref('EM02', y)}", [ref("EM01", y), ref("EM02", y)])),
        ("Printed Scope 1 and 2 total", "tCO2e", lambda y: (ref("EM04", y), [ref("EM04", y)])),
        ("Difference", "tCO2e", lambda y: (f"{ref('EM01', y)}+{ref('EM02', y)}-{ref('EM04', y)}", [ref("EM01", y), ref("EM02", y), ref("EM04", y)]))]),
    ("2. Scope 1 plus land-use change against the printed second total", [
        ("Scope 1 + land-use change", "tCO2e", lambda y: (f"{ref('EM01', y)}+{ref('EM08', y)}", [ref("EM01", y), ref("EM08", y)])),
        ("Printed second total", "tCO2e", lambda y: (ref("EM09", y), [ref("EM09", y)])),
        ("Difference", "tCO2e", lambda y: (f"{ref('EM01', y)}+{ref('EM08', y)}-{ref('EM09', y)}", [ref("EM01", y), ref("EM08", y), ref("EM09", y)]))]),
    ("3. Printed intensity against Scope 1 and 2 divided by company production", [
        ("Printed intensity", "tCO2e per tonne", lambda y: (ref("EM11", y), [ref("EM11", y)])),
        ("Scope 1 and 2 / production", "tCO2e per tonne", lambda y: (f"({ref('EM01', y)}+{ref('EM02', y)})/({ref('OP01', y)}*1000000)", [ref("EM01", y), ref("EM02", y), ref("OP01", y)])),
        ("Difference", "tCO2e per tonne", lambda y: (f"{ref('EM11', y)}-({ref('EM01', y)}+{ref('EM02', y)})/({ref('OP01', y)}*1000000)", [ref("EM11", y), ref("EM01", y), ref("EM02", y), ref("OP01", y)]))]),
    ("4. Year-on-year change in Scope 1 and 2", [
        ("Scope 1 + Scope 2", "tCO2e", lambda y: (f"{ref('EM01', y)}+{ref('EM02', y)}", [ref("EM01", y), ref("EM02", y)])),
        ("Change on the year before", "%", lambda y: ((f"({ref('EM01', y)}+{ref('EM02', y)})/({ref('EM01', y - 1)}+{ref('EM02', y - 1)})-1", [ref("EM01", y), ref("EM02", y), ref("EM01", y - 1), ref("EM02", y - 1)]) if y - 1 in COL else None))]),
]
r = 4
for title, lines_ in BLOCKS:
    put(ck, r, 1, title, bold=True, fill=SOFT)
    for c in range(2, 4 + len(YEARS)): put(ck, r, c, None, fill=SOFT)
    r += 1
    for lab, unit, fn in lines_:
        put(ck, r, 2, lab); put(ck, r, 3, unit)
        for k, y in enumerate(YEARS):
            got = fn(y)
            put(ck, r, 4 + k, frm(*got) if got else None, color=GREEN, fmt="0.0%" if unit == "%" else "0.0000" if "per tonne" in unit else "#,##0")
        r += 1
    r += 1
# the estimate, with the factor as an input
put(ck, r, 1, "5. Emissions from burning the coal sold: SANARA estimate (not a figure printed by the company)", bold=True, fill=SOFT)
for c in range(2, 4 + len(YEARS)): put(ck, r, c, None, fill=SOFT)
r += 1; f0 = r
put(ck, r, 2, "Factor used (choose)"); put(ck, r, 3, "choice"); sel = put(ck, r, 4, "IPCC default, sub-bituminous", color=BLUE, fill=YEL); r += 1
dv2 = DataValidation(type="list", formula1='"IPCC default, sub-bituminous,Indonesia national average"', allow_blank=False); ck.add_data_validation(dv2); dv2.add(sel.coordinate)
put(ck, r, 2, "IPCC 2006 default, sub-bituminous coal: net calorific value"); put(ck, r, 3, "TJ per thousand tonnes"); put(ck, r, 4, 18.9, color=BLUE, fill=YEL, fmt="0.0"); put(ck, r, 5, "Source: IPCC 2006 Guidelines, Vol. 2, Ch. 1, Table 1.2; value as quoted in Regulation (EU) 2018/2066 Annex VI, not checked against the IPCC table itself"); r += 1
put(ck, r, 2, "IPCC 2006 default, sub-bituminous coal: CO2 emission factor"); put(ck, r, 3, "tCO2 per TJ"); put(ck, r, 4, 96.1, color=BLUE, fill=YEL, fmt="0.0"); put(ck, r, 5, "Source: IPCC 2006 Guidelines, Vol. 2, Ch. 1, Table 1.4; same caveat"); r += 1
put(ck, r, 2, "Indonesia national average coal: net calorific value"); put(ck, r, 3, "TJ per thousand tonnes"); put(ck, r, 4, 19.8, color=BLUE, fill=YEL, fmt="0.0"); put(ck, r, 5, "Source: tekMIRA (Ministry of Energy and Mineral Resources), Indonesian Mining Journal, abstract"); r += 1
put(ck, r, 2, "Indonesia national average coal: CO2 emission factor"); put(ck, r, 3, "tCO2 per TJ"); put(ck, r, 4, 99.718, color=BLUE, fill=YEL, fmt="0.000"); put(ck, r, 5, "Source: same"); r += 1
put(ck, r, 2, "Factor applied = NCV x emission factor / 1000"); put(ck, r, 3, "tCO2 per tonne")
fac = put(ck, r, 4, f'=IF(D{f0}="Indonesia national average",D{f0 + 3}*D{f0 + 4},D{f0 + 1}*D{f0 + 2})/1000', fmt="0.000").coordinate; r += 2
hdr(ck, r, ["", "Line", "Unit"] + [str(y) for y in YEARS]); r += 1
FAC = "$" + fac[0] + "$" + fac[1:]
put(ck, r, 2, "Coal sold (as printed)"); put(ck, r, 3, "Million tonnes")
for k, y in enumerate(YEARS): put(ck, r, 4 + k, frm(ref("OP02", y), [ref("OP02", y)]), color=GREEN, fmt="#,##0.00")
r += 1
put(ck, r, 2, "Estimated CO2 from burning it = coal sold x factor"); put(ck, r, 3, "Million tCO2")
for k, y in enumerate(YEARS): put(ck, r, 4 + k, frm(f"{ref('OP02', y)}*{FAC}", [ref("OP02", y)]), color=GREEN, fmt="#,##0.0")
r += 1
put(ck, r, 2, "Multiple of printed Scope 1 and 2"); put(ck, r, 3, "times")
for k, y in enumerate(YEARS): put(ck, r, 4 + k, frm(f"{ref('OP02', y)}*{FAC}*1000000/({ref('EM01', y)}+{ref('EM02', y)})", [ref("OP02", y), ref("EM01", y), ref("EM02", y)]), color=GREEN, fmt="#,##0")
r += 2
put(ck, r, 2, "CO2 only; methane and nitrous oxide from combustion are left out. The factor is a default for a coal rank, not the measured energy content of the company's coal: read the result as an order of magnitude.", italic=True)
widths(ck, [52, 52, 22] + [16] * len(YEARS))

# ------------------------------------------------------------------------------------------------ SOURCES
so = wb.create_sheet("SOURCES")
hdr(so, 1, ["Document", "Link", "Pages read", "Cost (USD)", "How read"])
r = 2
for x in runs:
    put(so, r, 1, DOCS[x["label"]][0]); c = put(so, r, 2, DOCS[x["label"]][1]); c.hyperlink = DOCS[x["label"]][1]; c.font = Font(name=F, color="0563C1", underline="single", size=10)
    put(so, r, 3, x["pagesRead"]); put(so, r, 4, x["cost"], fmt="0.00"); put(so, r, 5, "Pilot pipeline: each page read twice (text, then image); figures kept only where both readings agree and the figure is on the page"); r += 1
for name, url, how in (("IPCC 2006 Guidelines for National Greenhouse Gas Inventories, Volume 2, Chapter 1", "https://www.ipcc-nggip.iges.or.jp/public/2006gl/pdf/2_Volume2/V2_1_Ch1_Introduction.pdf", "Default values taken as quoted in Regulation (EU) 2018/2066 Annex VI; the IPCC tables themselves were not opened"),
                       ("Regulation (EU) 2018/2066, Annex VI (UK retained version)", "https://legislation.gov.uk/eur/2018/2066/annex/VI/2020-12-31/data.xht", "Read on the web"),
                       ("Indonesian Mining Journal (tekMIRA): CO2 emission factor of Indonesian coal", "https://jurnal.tekmira.esdm.go.id/index.php/imj/article/view/687/763", "Abstract read on the web")):
    put(so, r, 1, name); c = put(so, r, 2, url); c.hyperlink = url; c.font = Font(name=F, color="0563C1", underline="single", size=10); put(so, r, 3, None); put(so, r, 4, None); put(so, r, 5, how); r += 1
put(so, r + 1, 1, "Not yet read: PTBA Sustainability Reports 2023 and 2022 (no link found on the company's site).", italic=True)
widths(so, [52, 70, 12, 12, 70])

out = pathlib.Path(__file__).parent / f"SANARA_Climate_Emissions_Datapoints_v{spec['version']}.xlsx"
wb.save(out); print(out.name, "·", len(spec["datapoints"]), "datapoints ·", len(NUM), "numeric ·", len(TXT), "statements")
