"""Build taxonomy/SANARA_Indicator_Taxonomy.xlsx from taxonomy_seed.py (first version only).
After this, the workbook is the source of truth and is edited by the QC team; re-running this
script would overwrite their edits — it refuses if the file exists unless --force.

  python3 -I pipeline/make_taxonomy_xlsx.py [--force]
"""
import argparse, os, sys, datetime as dt
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter
from openpyxl.formatting.rule import FormulaRule

sys.path.insert(0, os.path.dirname(__file__))
from taxonomy_seed import INDICATORS, REASON_CODES, PILLARS, VALUE_TYPES, STATUSES  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "taxonomy", "SANARA_Indicator_Taxonomy.xlsx")
VERSION = "0.2-draft"

COLS = [  # (header, width, expert_input?)
 ("indicator_id", 20, True), ("label_en", 36, True), ("label_id", 36, True), ("pillar", 8, True), ("value_type", 12, True),
 ("unit_allowed", 26, True), ("multiplier_words", 24, True), ("definition", 50, True), ("boundary_rule", 50, True),
 ("period_rule", 40, True), ("keywords_id", 50, True), ("keywords_en", 44, True), ("negative_keywords", 26, True),
 ("gri", 12, True), ("pojk51", 12, True), ("pspk", 18, True), ("tcfd", 18, True), ("issb", 18, True),
 ("example_quote_1", 50, True), ("example_quote_2", 50, True), ("extraction_notes", 50, True), ("qc_notes", 44, True),
 ("status", 10, True), ("owner", 14, True), ("changed_at", 12, True),
]

FONT = "Arial"
HDR_FILL = PatternFill("solid", fgColor="141311")
HDR_FONT = Font(name=FONT, bold=True, color="FFFFFF", size=10)
INPUT_FONT = Font(name=FONT, color="0000FF", size=10)
INPUT_FILL = PatternFill("solid", fgColor="FFFF00")
BODY_FONT = Font(name=FONT, size=10)
THIN = Side(style="thin", color="D9D5CE")
BORDER = Border(bottom=THIN)


def sheet_readme(wb):
    ws = wb.active; ws.title = "README"
    rows = [
     ("SANARA Intelligence — Indicator Taxonomy", True),
     (f"Version {VERSION} · generated {dt.date.today()} · owner: SANARA sustainability QC team", False),
     ("", False),
     ("What this workbook is", True),
     ("The single source of truth for what the extraction pipeline looks for in issuer reports, how it reads each item, and how it maps to GRI / POJK 51 / PSPK / TCFD / ISSB. Nothing in code hardcodes an indicator or a keyword: the pipeline imports this file as a numbered taxonomy version and records that version on every extracted row.", False),
     ("", False),
     ("How to edit", True),
     ("Blue text on yellow = expert input. Edit freely. Every row is one indicator. Add a row to add an indicator; set status=retired to remove one (never delete a row that has data behind it).", False),
     ("indicator_id must be unique and stable: PILLAR.TOPIC.DETAIL in capitals (e.g. ENV.GHG.S1). Changing an id orphans history — create a new id and retire the old one instead.", False),
     ("Lists (unit_allowed, keywords_*, negative_keywords, gri) are pipe-separated: a|b|c. First unit listed is the canonical storage unit.", False),
     ("keywords_id / keywords_en route pages to the model: a page is only sent for this indicator if at least one keyword appears. Too few keywords = missed disclosures (recall); too generic = wasted model calls. negative_keywords skip a page when present without a positive match nearby.", False),
     ("definition, boundary_rule, period_rule, extraction_notes are read by the model verbatim — write them as instructions to a careful junior analyst. qc_notes are for human reviewers only.", False),
     ("example_quote_1/2 are ILLUSTRATIVE patterns in this first version. Replace them with real approved quotes as they accumulate; the pipeline also pulls approved examples from the database automatically.", False),
     ("", False),
     ("Versioning", True),
     ("Save, then run pipeline/taxonomy_import.py (or ask the engineer). Each import is a new taxonomy_version; the gold-set evaluation reruns and reports the change in recall/precision per indicator before the version is used in production. Record what changed and why in the Changelog sheet.", False),
     ("", False),
     ("Verification needed by the QC team (first version)", True),
     ("1. POJK 51 annex references (column pojk51) were drafted from memory of SEOJK 16/SEOJK.04/2021 and must be checked against the SEOJK text.", False),
     ("2. PSPK paragraph references track OJK exposure drafts and will need re-cutting on final issuance.", False),
     ("3. Sector-specific indicators (ENV.LND.REHAB) apply only to extractives/plantation; decide whether to add banking-specific indicators (financed emissions, green portfolio share) for BBCA/BMRI/BBRI/BBNI.", False),
    ]
    for i, (text, bold) in enumerate(rows, start=1):
        c = ws.cell(row=i, column=1, value=text)
        c.font = Font(name=FONT, bold=bold, size=12 if i == 1 else 10)
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 120


def sheet_indicators(wb):
    ws = wb.create_sheet("Indicators")
    for j, (h, w, _) in enumerate(COLS, start=1):
        c = ws.cell(row=1, column=j, value=h); c.font = HDR_FONT; c.fill = HDR_FILL
        c.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.row_dimensions[1].height = 28
    today = dt.date.today().isoformat()
    for i, ind in enumerate(INDICATORS, start=2):
        for j, (h, _, is_input) in enumerate(COLS, start=1):
            v = ind.get(h, "")
            if h == "status": v = "active"
            if h == "owner": v = "QC team"
            if h == "changed_at": v = today
            c = ws.cell(row=i, column=j, value=v)
            c.font = INPUT_FONT if is_input else BODY_FONT
            if is_input: c.fill = INPUT_FILL
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.border = BORDER
        ws.row_dimensions[i].height = 60
    n = len(INDICATORS) + 1
    last = n + 200  # room for new rows
    # dropdowns
    def dv(formula, col):
        d = DataValidation(type="list", formula1=formula, allow_blank=True, showErrorMessage=True,
                           errorTitle="Invalid", error="Pick a value from the list (see Reference sheet).")
        ws.add_data_validation(d); d.add(f"{col}2:{col}{last}")
    col = {h: get_column_letter(j) for j, (h, _, _) in enumerate(COLS, start=1)}
    dv("=Reference!$A$2:$A$5", col["pillar"])
    dv("=Reference!$C$2:$C$5", col["value_type"])
    dv("=Reference!$E$2:$E$4", col["status"])
    # unique id check: highlight duplicates in red
    idc = col["indicator_id"]
    ws.conditional_formatting.add(f"{idc}2:{idc}{last}",
        FormulaRule(formula=[f'AND({idc}2<>"",COUNTIF(${idc}$2:${idc}${last},{idc}2)>1)'],
                    fill=PatternFill("solid", fgColor="F4CCCC"), font=Font(name=FONT, color="9B2C2C", bold=True)))
    # retired rows greyed
    stc = col["status"]
    ws.conditional_formatting.add(f"A2:{get_column_letter(len(COLS))}{last}",
        FormulaRule(formula=[f'${stc}2="retired"'], font=Font(name=FONT, color="8A8782", strike=True)))
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLS))}{n}"


def sheet_reference(wb):
    ws = wb.create_sheet("Reference")
    hdrs = [("A", "pillar"), ("B", "pillar_name"), ("C", "value_type"), ("D", ""), ("E", "status"), ("F", ""),
            ("G", "reason_code"), ("H", "reason_label"), ("I", "feeds_back_to"), ("J", ""), ("K", "unit_canonical"), ("L", "unit_aliases")]
    for colL, h in hdrs:
        c = ws[f"{colL}1"]; c.value = h; c.font = HDR_FONT; c.fill = HDR_FILL
    for i, (p, name) in enumerate(PILLARS, start=2):
        ws[f"A{i}"] = p; ws[f"B{i}"] = name
    for i, v in enumerate(VALUE_TYPES, start=2): ws[f"C{i}"] = v
    for i, v in enumerate(STATUSES, start=2): ws[f"E{i}"] = v
    for i, (code, label, fb) in enumerate(REASON_CODES, start=2):
        ws[f"G{i}"] = code; ws[f"H{i}"] = label; ws[f"I{i}"] = fb
    units = [("tCO2e", "ton CO2e|tonnes CO2e|tCO2-e|ton CO2 ekuivalen"), ("GJ", "gigajoule|gigajoules"), ("MWh", "megawatt hour|MWh"),
             ("megalitres", "ML|megaliter|juta liter"), ("m3", "meter kubik|cubic metres|m³"), ("tonnes", "ton|tons|metric tonnes"),
             ("ha", "hektar|hectares"), ("per 1,000,000 hours", "per million hours|per 1.000.000 jam kerja"),
             ("per 200,000 hours", "per 200.000 jam kerja"), ("IDR", "Rp|Rupiah"), ("USD", "US$|dolar AS"), ("%", "persen|percent")]
    for i, (u, al) in enumerate(units, start=2):
        ws[f"K{i}"] = u; ws[f"L{i}"] = al
    for colL, w in zip("ABCDEFGHIJKL", (8, 30, 12, 3, 10, 3, 22, 48, 28, 3, 22, 44)):
        ws.column_dimensions[colL].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.font = INPUT_FONT if c.value else BODY_FONT
            if c.value: c.fill = INPUT_FILL


def sheet_changelog(wb):
    ws = wb.create_sheet("Changelog")
    for j, h in enumerate(["date", "version", "who", "indicator_id(s)", "what changed", "why"], start=1):
        c = ws.cell(row=1, column=j, value=h); c.font = HDR_FONT; c.fill = HDR_FILL
    ws.append([dt.date.today().isoformat(), VERSION, "engineer", "all", "First draft: 36 indicators across E/S/G/X", "Starting dictionary for QC team review"])
    for c in ws[2]: c.font = BODY_FONT
    for colL, w in zip("ABCDEF", (12, 12, 14, 24, 50, 50)): ws.column_dimensions[colL].width = w


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--force", action="store_true"); a = ap.parse_args()
    if os.path.exists(OUT) and not a.force:
        sys.exit(f"{OUT} exists — it is the QC team's file now. Use --force only to regenerate the first draft.")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    wb = Workbook()
    sheet_readme(wb); sheet_indicators(wb); sheet_reference(wb); sheet_changelog(wb)
    wb.save(OUT)
    print("wrote", OUT, "indicators:", len(INDICATORS))


if __name__ == "__main__":
    main()
