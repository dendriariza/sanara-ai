from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import FormulaRule
from openpyxl.utils import get_column_letter as L

F = "Arial"
HDR = PatternFill("solid", fgColor="0F2A2C"); YEL = PatternFill("solid", fgColor="FFFF00"); SOFT = PatternFill("solid", fgColor="F3F5EE")
BLOCK = PatternFill("solid", fgColor="E4E97A")
thin = Side(style="thin", color="C9CFC2"); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
def hdr(ws, row, cols):
    for c, t in enumerate(cols, 1):
        x = ws.cell(row=row, column=c, value=t); x.font = Font(name=F, bold=True, color="FFFFFF", size=10); x.fill = HDR
        x.alignment = Alignment(wrap_text=True, vertical="center"); x.border = BOX
def put(ws, row, col, v, bold=False, color="000000", fill=None, wrap=True, fmt=None, italic=False, size=10):
    x = ws.cell(row=row, column=col, value=v); x.font = Font(name=F, bold=bold, color=color, size=size, italic=italic)
    x.alignment = Alignment(wrap_text=wrap, vertical="top"); x.border = BOX
    if fill: x.fill = fill
    if fmt: x.number_format = fmt
    return x
def widths(ws, ws_w):
    for i, w in enumerate(ws_w, 1): ws.column_dimensions[L(i)].width = w

SRC = "Bank Mandiri Sustainability Report 2025"
wb = Workbook()

ws = wb.active; ws.title = "READ ME"
rows = [
 ("SANARA Intelligence · Green Project Financing dataset · datapoint definitions", True),
 ("Draft v0.2 · 12 November 2026 · pilot company: Bank Mandiri (BMRI) · window: 2020 to 2025", False),
 ("", False),
 ("What changed from v0.1", True),
 ("Your four decisions are applied: all datapoints kept for the pilot; coal exposure stays 'Not disclosed' with mining recorded separately (new datapoint FN08); units recorded as printed with the suspected unit in Notes; and the next documents were read. Nothing has been extracted into the database.", False),
 ("New sheets: ALLOCATION HISTORY (how each bond's use of proceeds changed between reports) and SOURCES (every document with its link and how it was read). SCOPING DATA now has a 2022 column and annual report figures back to 2021. FINDINGS grew from 14 to 23. OPEN POINTS is now DECISIONS.", False),
 ("", False),
 ("What was read, and how", True),
 ("Local file, page-checked: Sustainability Report 2025. Every figure typed from it was matched to the text of its cited page; three pages (449, 450, 483) were read from the page image.", False),
 ("Web reading, page not checked: Sustainability Report 2024 (pages 2 to 57 and 279 to 333), Annual Report 2025 (pages 1 to 38 and 385 to 421), Sustainability Bond Report 2022, Sustainalytics Annual Review of 13 April 2022. These were read through a web reader that returns the text, not the file. The figures are marked 'web reading' wherever they appear and must be confirmed on the page before they are used.", False),
 ("Could not be opened in this session: Sustainability Reports 2022, 2021 and 2020; Green Bond Report 2023; Sustainability Bond Reports 2023, 2024 and 2025 and their reviews; the loans note in the Annual Report 2025. The links are on SOURCES.", False),
 ("Result for the window: 2022 to 2025 is covered. 2020 and 2021 are not: the tables for those years are in the 2022 report, which could not be opened. Only quarter-end press figures were found for them.", False),
 ("", False),
 ("Recording rules that apply to every datapoint", True),
 ("1. Record the figure and the unit exactly as printed. If the unit looks wrong, write the suspected unit in Notes; the reviewer corrects it.", False),
 ("2. Lending figures are bank only. Consolidated is used only for total assets and profit.", False),
 ("3. When two pages of one report disagree, record the data-table figure and list the other in Notes.", False),
 ("4. When a later report prints a different figure for an earlier year, the later report's figure is recorded and the earlier one kept in Notes.", False),
 ("5. Green and social portfolio figures are recorded as printed and never built from the categories.", False),
 ("6. A bond's allocation is a snapshot with an as-of date. Each report adds a snapshot; none is overwritten.", False),
 ("", False),
 ("Sheets", True),
 ("DATAPOINTS · INSTRUMENT RECORD · ALLOCATION HISTORY · SCOPING DATA (figures as printed, with pages) · CHECKS (formulas on the scoping data) · DUE DILIGENCE · FINDINGS · DECISIONS · SOURCES", False),
 ("", False),
 ("Colour legend", True),
 ("Blue text on yellow: a figure typed from a source (an input), or a cell for you to fill in. Black: a formula. Green: a formula that reads another sheet.", False),
]
for i, (t, b) in enumerate(rows, 1):
    c = ws.cell(row=i, column=1, value=t); c.font = Font(name=F, bold=b, size=14 if i == 1 else 10); c.alignment = Alignment(wrap_text=True, vertical="top")
ws.column_dimensions["A"].width = 130

ws = wb.create_sheet("DATAPOINTS")
cols = ["Datapoint ID", "Block", "Datapoint", "Definition", "How to Score / Record", "Result Type", "Unit of Measurement", "Allowed Values", "Scope",
        "Typical Reference", "Search Keywords (ID / EN)", "Core set", "Evidence status", "Seen at (Sustainability Report 2025 unless stated)", "Value seen for 2025 (as printed)",
        "Your decision", "Your comment"]
hdr(ws, 1, cols)
KK = "Record the amount in the bank's table of Sustainable Business Activity Categories for each year column. A dash printed in the table is recorded as 0 with 'Printed as dash' in Notes; a missing row is Not disclosed. Bank only."
D = []   # id, block, name, definition, rule, type, unit, allowed, scope, ref, keywords, core, status, seen, value
def dp(*a): D.append(a)
B1 = "A. Sustainable lending book"
dp("SF01", B1, "Total sustainable financing (KKUB)", "Outstanding loans the bank classifies under the twelve Sustainable Business Activity Categories of POJK 51/2017, at year end.",
   "Record the total as printed in the data table, for each year column. Bank only; if only a consolidated figure is given, record it and write 'Consolidated' in Notes. If printed in trillions, convert to billions and write 'Converted' in Notes. The twelve categories (KC01 to KC12) must add up to this figure; if they do not, record both and set Confidence = Low.",
   "Number", "IDR billion", "Number", "Bank only", "POJK 51/2017; OJK B.1, F.3", "kategori kegiatan usaha berkelanjutan; KKUB; pembiayaan berkelanjutan; sustainable financing; sustainable business activity", "Y", "Seen", "p. 406, 407", "315,841")
dp("SF02", B1, "Sustainable financing target for the year", "The bank's stated target for SF01 for the reporting year.", "Record the target as printed. If the target is a growth rate or a share, record it in Notes and leave Result blank.",
   "Number", "IDR billion", "Number", "Bank only", "OJK F.3; IFRS S2 metrics and targets", "target; realisasi; target KKUB", "", "Seen", "p. 166, 406", "294,250")
dp("SF03", B1, "Sustainable financing as % of total loans", "SF01 as a share of the bank's total loans, as the bank prints it.", "Record the percentage as printed. Do not calculate it. If two pages print different figures, record the one from the data table and list the other in Notes.",
   "Number", "% of total loans", "0–100", "Bank only", "OJK B.1", "persentase; porsi; share of sustainable financing; total kredit", "Y", "Seen", "p. 203, 406, 407", "21.11")
dp("SF04", B1, "Green portfolio", "The part of SF01 the bank labels green.", "Record the most precise printed figure (for example 166.2 trillion, not the rounded 166). Write in Notes which categories the bank counts as green if the report says or the arithmetic shows it. Do not calculate it from the categories.",
   "Number", "IDR billion", "Number", "Bank only", "GRI G4 FS8", "portofolio hijau; green portfolio; pembiayaan hijau; green financing", "Y", "Seen", "p. 9, 203, 407", "IDR166.2 trillion")
dp("SF05", B1, "Green portfolio as % of total loans", "SF04 as a share of total loans, as the bank prints it.", "Record the percentage as printed. Do not calculate it.", "Number", "% of total loans", "0–100", "Bank only", "GRI G4 FS8",
   "green activities; % of total credit; porsi hijau", "Y", "Seen", "p. 203", "11.1")
dp("SF06", B1, "Social portfolio", "The part of SF01 the bank labels social.", "Same rule as SF04. Write in Notes what it consists of (for Mandiri: MSME lending plus 'other environmentally friendly activities').",
   "Number", "IDR billion", "Number", "Bank only", "GRI G4 FS7", "portofolio sosial; social portfolio; UMKM; MSME", "Y", "Seen", "p. 9, 203, 407", "IDR149.6 trillion")
dp("SF07", B1, "Loans to certified sustainable palm oil customers", "Outstanding loans to customers holding ISPO and/or RSPO certification.", "Record the 'Certified' total. Record the unit exactly as printed even if it looks wrong, and write the suspected unit in Notes. Record 'In progress' under SF09, not here.",
   "Number", "IDR billion", "Number", "Bank only", "GRI G4 FS11", "ISPO; RSPO; sertifikasi; kelapa sawit; palm oil; certified", "Y", "Seen", "p. 408", "67,964 (printed unit: IDR million)")
dp("SF08", B1, "Number of certified sustainable palm oil customers", "Number of debtors holding ISPO and/or RSPO certification.", "Record the 'Certified' total across segments.", "Number", "Debtors", "Whole number", "Bank only", "GRI G4 FS10",
   "ISPO; RSPO; jumlah debitur; certified debtors", "", "Seen", "p. 408", "199")
dp("SF09", B1, "Loans to palm oil customers with certification in progress", "Outstanding loans to customers whose ISPO/RSPO certification is in progress.", "Record the 'In progress' total. Same unit rule as SF07.", "Number", "IDR billion", "Number", "Bank only", "GRI G4 FS11",
   "in progress; dalam proses; ISPO; RSPO", "", "Seen", "p. 408", "7,118 (printed unit: IDR million)")
B2 = "B. The twelve official categories"
cats = [("KC01", "Renewable energy", "energi terbarukan; renewable energy", "Y", "12,876"), ("KC02", "Energy efficiency", "efisiensi energi; energy efficiency", "", "– (dash)"),
        ("KC03", "Pollution prevention and control", "pencegahan dan pengendalian polusi; pollution prevention", "", "– (dash)"),
        ("KC04", "Sustainable management of natural resources and land use", "pengelolaan sumber daya alam hayati; penggunaan lahan; natural resources and land use", "Y", "115,662"),
        ("KC05", "Conservation of terrestrial and aquatic biodiversity", "konservasi keanekaragaman hayati; biodiversity", "", "– (dash)"),
        ("KC06", "Clean transportation", "transportasi ramah lingkungan; clean transportation", "Y", "10,299"),
        ("KC07", "Sustainable water and wastewater management", "pengelolaan air dan air limbah; water and wastewater", "", "5,789"),
        ("KC08", "Climate change adaptation", "adaptasi perubahan iklim; climate change adaptation", "", "– (dash)"),
        ("KC09", "Eco-efficient products", "produk yang mengurangi penggunaan sumber daya; eco-efficient", "", "15,047"),
        ("KC10", "Green buildings meeting recognised standards", "bangunan berwawasan lingkungan; green building", "", "6,539"),
        ("KC11", "Other environmentally friendly business activities", "kegiatan usaha berwawasan lingkungan lainnya; other environmentally friendly", "Y", "9,557"),
        ("KC12", "Micro, small and medium enterprise (MSME) activities", "UMKM; usaha mikro kecil menengah; MSME", "Y", "140,072")]
for cid, name, kw, core, val in cats:
    dp(cid, B2, name, f"Outstanding loans in the official category '{name}' (POJK 51/2017 technical guidelines).", KK, "Number", "IDR billion", "Number (0 allowed)", "Bank only",
       "POJK 51/2017; OJK B.1, F.3, F.26", kw, core, "Seen", "p. 406" if cid != "KC12" else "p. 407", val)
B3 = "C. Sustainable loan products"
PR = "Record the amount for each year column and write the basis in Notes: limit, outstanding or disbursed. If two pages give different amounts, record the data-table figure and list the other in Notes."
dp("SP01", B3, "Green loans", "Loans labelled as green loans under the Green Loan Principles.", PR, "Number", "IDR billion", "Number", "Bank only", "LMA Green Loan Principles; OJK F.26", "green loan; kredit hijau", "", "Seen", "p. 8, 208, 407", "IDR3.80 trillion (limit)")
dp("SP02", B3, "Social loans", "Loans labelled as social loans.", PR, "Number", "IDR billion", "Number", "Bank only", "LMA Social Loan Principles", "social loan; kredit sosial", "", "Seen", "p. 208, 407", "IDR0.25 trillion (limit)")
dp("SP03", B3, "Sustainability-linked loans", "Loans whose pricing depends on the borrower meeting sustainability targets.", PR, "Number", "IDR billion", "Number", "Bank only", "LMA Sustainability-Linked Loan Principles", "sustainability-linked loan; SLL", "Y", "Seen", "p. 8, 208, 407", "IDR4.11 trillion (limit)")
dp("SP04", B3, "Transition financing", "Financing labelled as transition finance (for Mandiri: Corporate-in-Transition Financing).", PR, "Number", "IDR billion", "Number (0 allowed)", "Bank only", "ICMA Climate Transition Finance Handbook; TKBI", "transition financing; corporate-in-transition; pembiayaan transisi", "", "Seen", "p. 209, 407", "– (dash); 0.74 trillion in 2023")
dp("SP05", B3, "Green mortgages", "Mortgages for certified green buildings.", PR, "Number", "IDR billion", "Number", "Bank only", "OJK F.26", "green mortgage; KPR hijau", "", "Seen", "p. 8, 214, 407", "IDR0.71 trillion")
dp("SP06", B3, "Electric vehicle financing", "Retail and other financing for battery electric vehicles.", PR, "Number", "IDR billion", "Number", "Bank only", "OJK F.26", "electric vehicle; kendaraan listrik; BEV", "", "Seen", "p. 208, 214, 408", "1,282 (p. 408); IDR1.8 trillion (p. 208, 214)")
dp("SP07", B3, "Revenue share from sustainable products", "Share of the bank's revenue that comes from its sustainable financing.", "Record the percentage as printed and copy the bank's description of what is included into Notes. Do not calculate it.",
   "Number", "% of total revenue", "0–100", "Bank only", "SASB FN-CB; IFRS S2", "revenue; pendapatan; contribution; kontribusi pendapatan", "Y", "Seen", "p. 208", "12.9 (2024: 7.4)")
dp("SP08", B3, "Bad-loan ratio of the sustainable portfolio", "Non-performing loan ratio the bank reports for its sustainable or green portfolio.", "Record the ratio as printed. Write in Notes which portfolio it covers; if the sentence does not say, write 'Scope not stated' and set Confidence = Low.",
   "Number", "%", "0–100", "Bank only", "OJK F.3", "NPL; non-performing loan; kredit bermasalah", "Y", "Seen", "p. 208", "0.01 (scope not stated)")
B4 = "D. Sustainable funding (totals; each instrument is on INSTRUMENT RECORD)"
dp("FU01", B4, "Sustainable funding outstanding", "Total nominal value of labelled funding (bonds, repos and similar) meeting sustainable activity criteria.", "Record the 'Funding' total from the data table for each year column. Write the basis in Notes: outstanding at year end, or raised during the year. The 2024 report used amounts raised in the year; the 2025 report uses amounts outstanding.", "Number", "IDR billion", "Number", "Bank only", "OJK B.1, C.4, F.3",
   "sustainable funding; pendanaan berkelanjutan; nominal produk", "Y", "Seen", "p. 202, 406", "28,341")
dp("FU02", B4, "Sustainable securities issued", "Nominal value of labelled securities issued by the bank.", "Record 'Issued Securities' from the data table.", "Number", "IDR billion", "Number", "Bank only", "OJK B.1", "issued securities; surat berharga yang diterbitkan", "", "Seen", "p. 406", "20,003")
dp("FU03", B4, "Sustainable securities as % of securities issued", "Labelled securities as a share of all securities the bank has issued.", "Record the percentage as printed.", "Number", "% of issued securities", "0–100", "Bank only", "OJK B.1", "persentase; issued securities; %", "Y", "Seen", "p. 407", "47.07")
dp("FU04", B4, "Green sukuk held", "Green sukuk the bank holds as an investment.", "Record as printed for each year column.", "Number", "IDR billion", "Number", "Bank only", "OJK F.26", "green sukuk; sukuk hijau", "", "Seen", "p. 208, 408", "4,483")
dp("FU05", B4, "Green bonds held", "Green bonds issued by others that the bank holds as an investment.", "Record as printed. Do not confuse with the bank's own green bond issuance.", "Number", "IDR billion", "Number", "Bank only", "OJK F.26", "green bond; investasi; realisasi", "", "Seen", "p. 208, 408", "88")
dp("FU06", B4, "Number of sustainable funding instruments", "Count of labelled funding products the bank reports.", "Record the count as printed. The names go on INSTRUMENT RECORD.", "Number", "Instruments", "Whole number", "Bank only", "OJK B.1", "jumlah produk; number of products; sustainable funding", "", "Seen", "p. 405", "5")
B5 = "E. Financed emissions and fossil sectors"
FEr = "Record the figure under the report's column year and write the data year in Notes (Mandiri's 2025 column uses financing data as of December 2024). Where a later report prints a different figure for the same year, record the later report's figure and keep the earlier one in Notes."
dp("FE01", B5, "Total financed emissions", "Greenhouse gas emissions attributed to the bank's loans and investments (Scope 3 category 15).", FEr, "Number", "Million tCO2e", "Decimal", "Bank only", "GRI 305-3; SASB FN-CB-410b; PCAF", "financed emissions; emisi pembiayaan; PCAF", "Y", "Seen", "p. 164, 165, 411", "20.3")
dp("FE02", B5, "Financed emissions intensity", "Financed emissions per rupiah financed.", FEr, "Number", "tCO2e / IDR billion", "Decimal", "Bank only", "GRI 305-4", "intensitas emisi; emissions intensity", "", "Seen", "p. 164, 411", "23.12")
dp("FE03", B5, "Financed emissions portfolio coverage", "Share of the loan portfolio included in the financed emissions calculation.", "Record the percentage as printed.", "Number", "% of loan portfolio", "0–100", "Bank only", "PCAF", "coverage; cakupan portofolio", "Y", "Seen", "p. 164, 411", "60.9")
dp("FE04", B5, "Financed emissions: coal", "Financed emissions the bank attributes to the coal sector.", FEr + " If the sector is not in the bank's list, set Not disclosed.", "Number", "Million tCO2e", "Decimal", "Bank only", "SASB FN-CB-410b.2", "coal; batu bara; absolute emissions by sector", "Y", "Seen", "p. 166, 411", "1.04")
dp("FE05", B5, "Financed emissions: oil and gas", "Financed emissions attributed to the oil and gas sector.", FEr, "Number", "Million tCO2e", "Decimal", "Bank only", "SASB FN-CB-410b.2", "oil and gas; minyak dan gas", "", "Seen", "p. 166, 411", "3.14")
dp("FE06", B5, "Financed emissions: power generation", "Financed emissions attributed to power generation.", FEr, "Number", "Million tCO2e", "Decimal", "Bank only", "SASB FN-CB-410b.2", "power generation; pembangkit listrik", "", "Seen", "p. 166, 411", "2.27")
B6 = "F. Policy and targets"
dp("PO01", B6, "Policy: no financing of new coal mining", "Whether the bank states it does not finance new coal mining operations.", "Y only if the report states an exclusion in so many words; copy the sentence. A list of conditions that still permits the financing is N.",
   "Y/N", "—", "Y; N", "Bank", "OJK credit policy; SASB FN-CB-410a", "coal; batu bara; tidak membiayai; exclusion; new mining", "Y", "Seen", "p. 187", "Y: 'Not providing financing to new mining operations (exploration phase)'")
dp("PO02", B6, "Policy on new coal-fired power plants", "The bank's stated position on financing new coal-fired power plants.", "Choose the value that matches the report's wording and copy the sentence. 'Conditional' when financing is permitted subject to stated conditions.",
   "Category", "—", "Excluded; Conditional; No restriction stated", "Bank", "SASB FN-CB-410a", "PLTU; coal-fired power plant; phase-out; RUPTL", "Y", "Seen", "p. 187", "Conditional (term must consider PLN's coal phase-out plan)")
dp("PO03", B6, "Coal sector loan exposure", "Outstanding loans to the coal sector, in rupiah or as a share of loans.", "Record only a figure the bank itself prints for coal. Do not use the mining sector total as a substitute; if only that is printed, set Not disclosed. The mining figure goes under FN08, labelled as mining.",
   "Number", "IDR billion", "Number", "Bank only", "SASB FN-CB-410a.1", "coal exposure; eksposur batu bara; sektor pertambangan", "Y", "Not seen in this report", "Searched all 490 pages: no rupiah figure for coal lending", "")
dp("PO04", B6, "Net zero target year for financing", "The year by which the bank targets net zero financed emissions.", "Record the year as printed.", "Number", "Year", "Year", "Bank", "IFRS S2", "net zero; NZE; 2060", "", "Seen", "p. 164, 165", "2060")
dp("PO05", B6, "Interim targets for financed emissions", "Whether the bank states dated interim targets for financed emissions or for high-emitting sectors.", "Y only if a target has both a number and a year before the net zero year; copy it into Notes.", "Y/N", "—", "Y; N", "Bank", "IFRS S2", "interim target; sector target; 2030", "", "Not seen in this report", "No dated interim target found on the pages read", "")
dp("PO06", B6, "Sustainable financing linked to Board pay", "Whether sustainable financing is a KPI linked to the Board of Directors' remuneration.", "Y only if the report links the KPI to remuneration; copy the wording.", "Y/N", "—", "Y; N", "Bank", "GRI 2-19", "KPI; remunerasi; Direksi; compensation", "", "Seen", "p. 120", "Y")
B7 = "G. Classification and external review"
dp("FW01", B7, "Classification basis for sustainable financing", "The rules or frameworks the bank says it uses to classify financing as sustainable.", "List every basis named, separated by semicolons, with the year where given.", "Text", "—", "List", "Bank", "POJK 51/2017; TKBI", "framework; taksonomi; POJK 51; TKBI; classification",
   "Y", "Seen", "p. 166, 178, 180, 202", "POJK 51/2017 categories; Sustainable Finance Framework (2024); TKBI and THI quarterly reporting")
dp("FW02", B7, "Second-party opinion on the framework", "Provider of an independent opinion on the bank's sustainable finance or bond framework.", "Record the provider's name for each framework. If none is named, N.", "Text", "—", "Name or N", "Bank", "ICMA external review guidelines", "second party opinion; SPO", "", "Seen", "p. 179, 211", "S&P Global Ratings (2024 framework); Sustainalytics (2021 bond framework)")
dp("FW03", B7, "External review of allocation and impact reports", "Who reviewed the bank's reports on the use and impact of bond proceeds.", "Record each reviewer and the instrument it covers.", "Text", "—", "Name or N", "Bank", "POJK 18/2023; POJK 60/2017", "external review; annual review; verifikasi", "", "Seen", "p. 211, 460", "SDGs Hub, University of Indonesia (Green Bond Phase I)")
B8 = "H. Financial context (from the annual report)"
AR = "Record from the annual report's key figures table for each year column. Not from Yahoo."
WR = "Seen (web reading)"
dp("FN01", B8, "Total loans (bank only)", "Gross loans of the bank without subsidiaries, at year end.", AR + " This is the denominator behind SF03 and SF05. If the annual report prints only the consolidated figure, set Not disclosed and keep any press figure in Notes with its source.", "Number", "IDR billion", "Number", "Bank only", "Annual report key figures", "total kredit; loans; bank only", "Y", "Seen (press only)", "Annual Report 2025 p. 17 and 34 print consolidated loans only. Bank only comes from a director's statement in the press, 5 February 2026", "IDR1,497 trillion (press). Implied by SF01 ÷ SF03: 1,496 trillion")
dp("FN02", B8, "Total assets (consolidated)", "Total consolidated assets at year end.", AR, "Number", "IDR billion", "Number", "Consolidated", "Annual report key figures", "total aset; total assets", "", "Seen", "p. 8. Annual Report 2025 p. 34 agrees (web reading)", "IDR2,829.95 trillion")
dp("FN03", B8, "Net profit (consolidated)", "Consolidated net profit for the year attributable to the parent.", AR, "Number", "IDR billion", "Number", "Consolidated", "Annual report key figures", "laba bersih; net profit", "", "Seen", "p. 8. Annual Report 2025 p. 36 agrees (web reading)", "IDR56.3 trillion")
dp("FN04", B8, "Gross bad-loan ratio (bank only)", "Gross non-performing loan ratio of the bank.", AR, "Number", "%", "0–100", "Bank only", "Annual report key ratios", "NPL gross", "Y", WR, "Annual Report 2025 p. 37", "0.96")
dp("FN05", B8, "Net interest margin", "Net interest margin of the bank.", AR, "Number", "%", "0–100", "Bank only", "Annual report key ratios", "NIM; marjin bunga bersih", "", WR, "Annual Report 2025 p. 37", "4.59")
dp("FN06", B8, "Return on assets", "Return on assets of the bank.", AR, "Number", "%", "Number", "Bank only", "Annual report key ratios", "ROA", "", WR, "Annual Report 2025 p. 37", "3.19")
dp("FN07", B8, "Total securities issued", "Value of all securities the bank has issued. Denominator behind FU03.", AR + " Write the basis in Notes: bank only or consolidated, nominal or net.", "Number", "IDR billion", "Number", "As printed", "Annual report notes", "surat berharga yang diterbitkan; securities issued", "", WR, "Annual Report 2025 p. 35 prints the consolidated net figure. The bank-only nominal behind FU03 is not confirmed", "62,205,231 (IDR million, consolidated, net)")
dp("FN08", B8, "Mining sector loans", "Outstanding loans to the mining sector from the table of loans by economic sector in the notes to the financial statements. Not a coal figure.", "Record the mining line as printed, with its basis (bank only or consolidated) in Notes. Where the table prints rupiah and foreign-currency loans as separate rows with no mining total, record both rows and their sum; the sum is calculated, not printed, and is marked as calculated. Always label it mining and never present it as coal exposure. This is where the mining figure goes when PO03 is Not disclosed.", "Number", "IDR billion", "Number", "As printed", "Notes to the financial statements: loans by economic sector", "tambang; pertambangan; mining; sektor ekonomi; economic sector", "", "Not yet seen", "Audited financial statements 2025, note 65(k), p. 508 and 509 (rupiah and foreign-currency rows, consolidated)", "")
r = 2; last_block = None
for d in D:
    for c, v in enumerate(d, 1): put(ws, r, c, v, bold=(c == 1))
    put(ws, r, 16, "Keep", color="0000FF", fill=YEL); put(ws, r, 17, "Kept 12 November 2026; source is the audited financial statements" if d[0] == "FN08" else None, color="0000FF", fill=YEL)
    r += 1
N_DP = len(D); END = r - 1
dv = DataValidation(type="list", formula1='"Keep,Change,Drop"', allow_blank=True); ws.add_data_validation(dv); dv.add(f"P2:P{END}")
ws.conditional_formatting.add(f"P2:P{END}", FormulaRule(formula=['$P2="Drop"'], fill=PatternFill("solid", fgColor="F4CCCC")))
ws.conditional_formatting.add(f"P2:P{END}", FormulaRule(formula=['$P2="Change"'], fill=PatternFill("solid", fgColor="FCE5CD")))
ws.conditional_formatting.add(f"P2:P{END}", FormulaRule(formula=['$P2="Keep"'], fill=PatternFill("solid", fgColor="D9EAD3")))
ws.conditional_formatting.add(f"M2:M{END}", FormulaRule(formula=['LEFT($M2,3)="Not"'], fill=PatternFill("solid", fgColor="FCE5CD")))
ws.conditional_formatting.add(f"M2:M{END}", FormulaRule(formula=['LEFT($M2,6)="Seen ("'], fill=PatternFill("solid", fgColor="FFF2CC")))
widths(ws, [10, 22, 30, 44, 60, 10, 14, 16, 12, 22, 34, 7, 14, 26, 30, 12, 34]); ws.freeze_panes = "D2"; ws.auto_filter.ref = f"A1:Q{END}"
s = END + 2
put(ws, s, 3, "Counts (formulas)", bold=True)
put(ws, s + 1, 3, "Datapoints in this draft"); put(ws, s + 1, 4, f"=COUNTA(A2:A{END})")
put(ws, s + 2, 3, "Seen in the local file and page-checked"); put(ws, s + 2, 4, f'=COUNTIF(M2:M{END},"Seen")')
put(ws, s + 3, 3, "Seen by web reading or in press, page not checked"); put(ws, s + 3, 4, f'=COUNTIF(M2:M{END},"Seen (*")')
put(ws, s + 4, 3, "Not yet seen"); put(ws, s + 4, 4, f'=COUNTIF(M2:M{END},"Not*")')
put(ws, s + 5, 3, "In the core set"); put(ws, s + 5, 4, f'=COUNTIF(L2:L{END},"Y")')
put(ws, s + 6, 3, "Decisions recorded"); put(ws, s + 6, 4, f"=COUNTA(P2:P{END})")

sd = wb.create_sheet("SCOPING DATA")
hdr(sd, 1, ["Ref", "Item (as labelled in the source)", "Unit as printed", "2025", "2024", "2023", "2022", "2021", "Page", "Note", "Source and how read"])
LOC = "Sustainability Report 2025, local file, page-checked"
MIX = "2023 to 2025: Sustainability Report 2025, local file, page-checked. 2022: Sustainability Report 2024 p. 283 to 286, web reading, page not checked"
ARW = "Annual Report 2025, web reading, page not checked"
_ = None
S = [
 ("SF01", "Total KKUB portfolio", "IDR billion", 315841, 292507, 264080, 228764, _, "406, 407", "Press reports IDR228.8 trillion for December 2022", MIX),
 ("SF02", "Target: total loans for sustainable business activities", "IDR billion", 294250, _, _, _, _, "406", "Only the 2025 target is printed", LOC),
 ("SF03", "% of sustainable financing to total bank loans (data table, p. 406)", "%", 21.11, 22.32, 24.30, 24.50, _, "406", "Printed with decimal commas for 2024 and 2023. Press reports 24.5% for December 2022", MIX),
 ("SF03b", "% share of sustainable financing (second table, p. 407)", "%", 21.11, 22.31, 24.32, _, _, "407", "Differs from p. 406 for 2024 and 2023", LOC),
 ("SF04", "Green portfolio (p. 407; 2022 from the 2024 report)", "IDR trillion", 166, 149, 129, 106.4, _, "407", "p. 9 and 203 print 166.2 for 2025. The 2024 report prints 129.20 for 2023", MIX),
 ("SF06", "Social portfolio (p. 407; 2022 from the 2024 report)", "IDR trillion", 150, 144, 135, 122.4, _, "407", "p. 9 and 203 print 149.6 for 2025. The 2024 report prints 134.87 for 2023", MIX),
 ("KC01", "Renewable energy", "IDR billion", 12876, 11773, 9727, 6149, _, "406", "", MIX),
 ("KC02", "Energy efficiency", "IDR billion", 0, 0, 0, 0, _, "406", "Printed as dash", MIX),
 ("KC03", "Pollution prevention and control", "IDR billion", 0, 0, 0, 0, _, "406", "Printed as dash", MIX),
 ("KC04", "Sustainable management of natural resources and land use", "IDR billion", 115662, 111432, 102413, 92956, _, "406", "", MIX),
 ("KC05", "Conservation of terrestrial and aquatic biodiversity", "IDR billion", 0, 0, 0, 0, _, "406", "Printed as dash", MIX),
 ("KC06", "Clean transportation", "IDR billion", 10299, 7545, 3926, 3107, _, "406", "", MIX),
 ("KC07", "Water and wastewater treatment", "IDR billion", 5789, 1176, 1171, 867, _, "406", "", MIX),
 ("KC08", "Climate change adaptation", "IDR billion", 0, 0, 0, 0, _, "406", "Printed as dash", MIX),
 ("KC09", "Eco-efficient products that reduce resource use and pollution", "IDR billion", 15047, 10621, 5354, 3307, _, "406", "", MIX),
 ("KC10", "Green buildings meeting standards/certifications", "IDR billion", 6539, 6268, 6612, 16, _, "406", "16 in 2022, 6,612 in 2023", MIX),
 ("KC11", "Other environmentally friendly business activities", "IDR billion", 9557, 9644, 8776, 5067, _, "406", "", MIX),
 ("KC12", "MSME activities (KKUB table)", "IDR billion", 140072, 133548, 126101, 117295, _, "407", "The MSME breakdown table on the same page totals 125,488 for 2023", MIX),
 ("SF07", "Outstanding loans, ISPO/RSPO certified, total", "IDR million (as printed)", 67964, 89666, 97309, _, _, "408", "Magnitude suggests IDR billion", LOC),
 ("SF09", "Outstanding loans, ISPO/RSPO in progress, total", "IDR million (as printed)", 7118, 20520, 13281, _, _, "408", "Magnitude suggests IDR billion", LOC),
 ("SF08", "Customers with ISPO/RSPO certification, total", "Debtors", 199, 211, 307, _, _, "408", "", LOC),
 ("SP01", "Green loan", "IDR trillion", 3.8, 3.78, 3.50, 4.67, _, "407", "p. 208 calls it a limit", MIX),
 ("SP03", "Sustainability-linked loan", "IDR trillion", 4.11, 3.02, 0.65, 1.49, _, "407", "p. 208 calls it a limit", MIX),
 ("SP05", "Green mortgage", "IDR trillion", 0.71, 0.58, _, _, _, "407", "2023 printed as dash", LOC),
 ("SP06", "Electric vehicle financing", "IDR billion", 1282, 910, 393, _, _, "408", "p. 208 and 214 print IDR1.8 trillion for 2025", LOC),
 ("SP07", "Revenue from sustainable products, % of total revenue", "%", 12.9, 7.4, _, _, _, "208", "Bank only", LOC),
 ("SP08", "NPL ratio (sustainable products sentence)", "%", 0.01, _, _, _, _, "208", "Scope not stated", LOC),
 ("FU01", "Sustainable funding, nominal value", "IDR billion", 28341, 17876, 17318, _, _, "406", "The 2024 report prints 18,000, 5,000 and 12,454 for 2024, 2023 and 2022 under 'fundraising': amounts raised in the year, not outstanding", LOC),
 ("FU02", "Issued securities meeting the criteria", "IDR billion", 20003, 9829, 9619, _, _, "406", "", LOC),
 ("FU03", "Issued securities, % of total", "%", 47.07, 36.13, 23.47, _, _, "407", "", LOC),
 ("FU04", "Green sukuk held", "IDR billion", 4483, 3116, 3047, _, _, "408", "", LOC),
 ("FU05", "Green bond held", "IDR billion", 88, 292, 180, _, _, "408", "", LOC),
 ("FE01", "Total financed emissions", "Million tCO2e", 20.3, 19.4, 18.1, _, _, "165, 411", "Each column uses the prior December's financing data", LOC),
 ("FE02", "Financed emissions intensity", "tCO2e / IDR billion", 23.12, 26.40, 31.83, _, _, "411", "", LOC),
 ("FE03", "Financed emissions portfolio coverage", "%", 60.9, 56.1, 44.4, _, _, "411", "", LOC),
 ("FE04", "Absolute emissions: coal", "Million tCO2e", 1.04, 0.63, 0.55, _, _, "411", "The 2024 report prints 0.62 for 2024 (web reading)", LOC),
 ("FE05", "Absolute emissions: oil and gas", "Million tCO2e", 3.14, 1.22, 1.38, _, _, "411", "", LOC),
 ("FE06", "Absolute emissions: power generation", "Million tCO2e", 2.27, 2.23, 2.38, _, _, "411", "The 2024 report prints 2.40 for 2023 (web reading)", LOC),
 ("FN02", "Total consolidated assets", "IDR trillion", 2829.95, 2427.22, 2174.21, _, _, "8", "", LOC),
 ("FN03", "Net consolidated profit", "IDR trillion", 56.3, 55.78, 55.06, _, _, "8", "", LOC),
 ("AR1", "Loans and sharia receivables/financing, consolidated", "IDR million", 1849967956, 1623216612, 1359832195, 1172599882, 1026224827, "AR 34", "The chart on AR p. 17 and the press give IDR1,895 trillion consolidated for 2025. The basis of the difference was not read", ARW),
 ("AR2", "Total assets, consolidated", "IDR million", 2829948026, 2427223262, 2174219449, 1992544687, 1725611128, "AR 34", "", ARW),
 ("AR3", "Net income attributable to parent", "IDR million", 56293950, 55782742, 55060057, 41170637, 28028155, "AR 36", "", ARW),
 ("AR4", "Debt securities issued, net, consolidated", "IDR million", 62205231, 41141067, 50317764, 45774139, 45138342, "AR 35", "", ARW),
 ("FN04", "Gross NPL ratio, bank only", "%", 0.96, 0.97, 1.02, 1.88, 2.81, "AR 37", "", ARW),
 ("FN05", "Net interest margin, bank only", "%", 4.59, 4.93, 5.25, 5.16, 4.73, "AR 37", "", ARW),
 ("FN06", "Return on assets, bank only", "%", 3.19, 3.59, 4.03, 3.30, 2.53, "AR 37", "", ARW),
 ("AR5", "MSME loans, individual (bank only), asset quality table", "IDR million", 140071800, _, _, _, _, "AR 405", "", ARW),
 ("AR6", "Non-MSME loans, individual (bank only), asset quality table", "IDR million", 1342898565, _, _, _, _, "AR 405", "MSME plus non-MSME is 1,482,970 billion, below the 1,497 trillion in the press. Basis of the gap not read", ARW),
 ("PR1", "Bank-only loans, December 2025 (director's statement)", "IDR trillion", 1497, _, _, _, _, "Press", "Reported by CNBC Indonesia, 5 February 2026, and IQPlus via BCA Sekuritas, 6 February 2026. A Kontan article of 5 February 2026 labels 1,894 trillion as bank only; that is the consolidated figure", "Press, web search"),
]
ROW = {}
for i, (ref, item, unit, a, b, c, d2, e2, pg, note, how) in enumerate(S, 2):
    ROW[ref] = i
    put(sd, i, 1, ref, bold=True); put(sd, i, 2, item); put(sd, i, 3, unit)
    for col, v in ((4, a), (5, b), (6, c), (7, d2), (8, e2)):
        fmt = "#,##0.00" if isinstance(v, float) and v < 1000 else "#,##0"
        put(sd, i, col, v, color="0000FF", fill=YEL, fmt=fmt)
    put(sd, i, 9, pg); put(sd, i, 10, note); put(sd, i, 11, how)
n = len(S) + 3
put(sd, n, 1, "Pages are those of the Sustainability Report 2025, English edition, unless prefixed AR (Annual Report 2025). A dash in the source is entered as 0 where noted. Blank means not printed in the sources read.", italic=True); sd.merge_cells(start_row=n, start_column=1, end_row=n, end_column=11)
n += 2
put(sd, n, 1, "Bond impact figures (as printed)", bold=True); n += 1
hdr(sd, n, ["Ref", "Project (as labelled)", "Instrument and report", "Energy generated (MWh per year)", "Emissions avoided (tCO2e per year)", "", "", "", "Page", "Note", "Source and how read"])
W24 = "Sustainability Report 2024, web reading, page not checked"
IMP = [("IM0", "Hydro power plant", "Green Bond Phase I, report as of October 2024", 533038, 58364, "SR 2024 p. 328", "Report says 'minimum avoided'", W24),
       ("IM1", "Hydro power plant", "Green Bond Phase I, report as of October 2025", 524218, 58364, "459", "Report says 'minimum avoided'", LOC),
       ("IM2", "Hydro Power Plant Project #1", "Sustainability Bond USD, report as of October 2025", 104317, 83975, "484", "", LOC),
       ("IM3", "Hydro Power Plant Project #2", "Sustainability Bond USD, report as of October 2025", 29587, 27812, "484", "", LOC),
       ("IM4", "Hydro Power Plant Project #3", "Sustainability Bond USD, report as of October 2025", 73624, 69943, "484", "", LOC),
       ("IM5", "Hydro Power Plant Project #4", "Sustainability Bond USD, report as of October 2025", 137957, 129680, "484", "", LOC)]
for j, (ref, proj, inst, mwh, t, pg, note, how) in enumerate(IMP, n + 1):
    ROW[ref] = j
    put(sd, j, 1, ref, bold=True); put(sd, j, 2, proj); put(sd, j, 3, inst)
    put(sd, j, 4, mwh, color="0000FF", fill=YEL, fmt="#,##0"); put(sd, j, 5, t, color="0000FF", fill=YEL, fmt="#,##0")
    for c in (6, 7, 8): put(sd, j, c, None)
    put(sd, j, 9, pg); put(sd, j, 10, note); put(sd, j, 11, how)
n = j + 1
for ref, lab, v in (("EF1", "Emission factor cited: Sumatra Selatan interconnection grid (tCO2e per MWh)", 0.95), ("EF2", "Second factor cited, labelled as the hydro plant factor (tCO2e per MWh)", 0.84)):
    ROW[ref] = n
    put(sd, n, 1, ref, bold=True); put(sd, n, 2, lab); put(sd, n, 3, "Green Bond Phase I, report as of October 2024")
    put(sd, n, 4, v, color="0000FF", fill=YEL, fmt="0.00")
    for c in (5, 6, 7, 8): put(sd, n, c, None)
    put(sd, n, 9, "SR 2024 p. 328"); put(sd, n, 10, "Source cited by the report: energy ministry electricity emission factors, 2019"); put(sd, n, 11, W24); n += 1
n += 1
put(sd, n, 1, "Earlier years and context: press only, not year-end report tables", bold=True); n += 1
hdr(sd, n, ["Ref", "Item", "Unit", "Value", "Share of total loans, %", "", "", "", "Date of figure", "Note", "Source"])
PX = [("PX1", "Sustainable financing (KKUB)", "IDR trillion", 148.19, 20.4, "December 2019", "Described in the article as green lending; MSME was the largest part", "Bisnis, 4 February 2020"),
      ("PX2", "Sustainable financing (KKUB)", "IDR trillion", 156.8, 20.9, "September 2020", "", "Kontan, 12 January 2021"),
      ("PX3", "Sustainable financing (KKUB)", "IDR trillion", 187.4, 23, "September 2021", "", "Kontan, 7 December 2021"),
      ("PX4", "Sustainable financing (KKUB)", "IDR trillion", 228.8, 24.5, "December 2022", "Agrees with SF01 and SF03 for 2022. Green: 106.4 trillion, 11.4%", "Bisnis, 15 March 2023"),
      ("PX5", "Mining services, corporate segment portfolio", "IDR trillion", 86, _, "September 2025", "Not year end. Corporate segment only. Not coal-specific", "Bisnis, 1 December 2025")]
for j, (ref, item, unit, v, sh, dt, note, how) in enumerate(PX, n + 1):
    ROW[ref] = j
    put(sd, j, 1, ref, bold=True); put(sd, j, 2, item); put(sd, j, 3, unit)
    put(sd, j, 4, v, color="0000FF", fill=YEL, fmt="#,##0.00"); put(sd, j, 5, sh, color="0000FF", fill=YEL, fmt="0.0")
    for c in (6, 7, 8): put(sd, j, c, None)
    put(sd, j, 9, dt); put(sd, j, 10, note); put(sd, j, 11, how)
widths(sd, [8, 52, 22, 16, 16, 16, 16, 16, 12, 56, 44]); sd.freeze_panes = "D2"

ck = wb.create_sheet("CHECKS")
hdr(ck, 1, ["Check", "What it tests", "2025", "2024", "2023", "2022", "Reading"])
G = Font(name=F, color="008000", size=10)
YC = [(3, "D"), (4, "E"), (5, "F"), (6, "G")]
R = lambda ref, y: f"'SCOPING DATA'!{y}{ROW[ref]}"
nx = lambda y: chr(ord(y) + 1)
def g(cells, expr): return "=IF(AND(" + ",".join(f"ISNUMBER({c})" for c in cells) + ")," + expr + ',"")'
def frow(r, name, what, f, reading, fmt="#,##0", only=None):
    put(ck, r, 1, name, bold=True); put(ck, r, 2, what)
    for col, y in YC:
        x = put(ck, r, col, f(y) if (only is None or y in only) else None, fmt=fmt); x.font = G
    put(ck, r, 7, reading)
cat = lambda y: f"SUM('SCOPING DATA'!{y}{ROW['KC01']}:{y}{ROW['KC12']})"
grn = lambda y: f"SUM('SCOPING DATA'!{y}{ROW['KC01']}:{y}{ROW['KC10']})"
imp = lambda y: f"{R('SF01', y)}/({R('SF03', y)}/100)"
frow(2, "1. Categories add up", "Sum of the twelve categories", lambda y: "=" + cat(y), "")
frow(3, "", "Sum minus the printed total (SF01). Should be 0", lambda y: g([R('SF01', y)], f"{cat(y)}-{R('SF01', y)}"), "2024 is off by 500: one printed figure for 2024 is wrong. The green side ties (next check), so the error is in MSME, in 'other', or in the total. 2022 ties.")
frow(4, "2. What 'green' contains", "Categories 1 to 10 (all green categories except 'other'), IDR billion", lambda y: "=" + grn(y), "")
frow(5, "", "Printed green portfolio, converted to IDR billion", lambda y: g([R('SF04', y)], f"{R('SF04', y)}*1000"), "Matches categories 1 to 10 within rounding in all four years, so 'other environmentally friendly' is not in the green figure and the grouping did not change between 2022 and 2025.")
frow(6, "", "MSME + 'other environmentally friendly', IDR billion", lambda y: g([R('KC12', y), R('KC11', y)], f"{R('KC12', y)}+{R('KC11', y)}"), "")
frow(7, "", "Printed social portfolio, converted to IDR billion", lambda y: g([R('SF06', y)], f"{R('SF06', y)}*1000"), "2025, 2023 and 2022 match within rounding. 2024 is short by about 800, which the missing 500 would close.")
frow(8, "3. Make-up of the green book", "Renewable energy as % of categories 1 to 10", lambda y: f"={R('KC01', y)}/{grn(y)}", "", "0.0%")
frow(9, "", "Natural resources and land use as % of categories 1 to 10", lambda y: f"={R('KC04', y)}/{grn(y)}", "One category is 70% to 87% of the green book. Its share falls each year as other categories grow.", "0.0%")
frow(10, "4. Certified palm oil inside land use", "Certified palm oil loans ÷ land use category (if the printed 'IDR million' is really IDR billion)", lambda y: g([R('SF07', y), R('KC04', y)], f"{R('SF07', y)}/{R('KC04', y)}"), "Falls sharply. Either the unit reading is wrong or a growing part of the category is not certified. Due diligence item.", "0.0%")
frow(11, "5. Implied total loans", "SF01 ÷ SF03, IDR billion", lambda y: g([R('SF01', y), R('SF03', y)], imp(y)), "2025 is confirmed by check 8.")
frow(12, "", "Year-on-year growth of implied total loans", lambda y: g([R('SF01', y), R('SF03', y), R('SF01', nx(y)), R('SF03', nx(y))], f"{imp(y)}/({imp(nx(y))})-1"), "Total loans grow faster than sustainable loans from 2023, which is why the share falls.", "0.0%")
frow(13, "", "Year-on-year growth of sustainable financing", lambda y: g([R('SF01', y), R('SF01', nx(y))], f"{R('SF01', y)}/{R('SF01', nx(y))}-1"), "", "0.0%")
frow(14, "6. Funding against lending", "Sustainable funding ÷ green portfolio (categories 1 to 10)", lambda y: g([R('FU01', y)], f"{R('FU01', y)}/{grn(y)}"), "Labelled funding covers a small part of the green book; most green lending is funded from general deposits.", "0.0%")
frow(15, "7. Implied securities issued", "FU02 ÷ FU03, IDR billion", lambda y: g([R('FU02', y), R('FU03', y)], f"{R('FU02', y)}/({R('FU03', y)}/100)"), "")
frow(16, "", "Annual report: debt securities issued, net, consolidated, IDR billion", lambda y: g([R('AR4', y)], f"{R('AR4', y)}/1000"), "")
frow(17, "", "Implied ÷ annual report figure", lambda y: g([R('FU02', y), R('FU03', y), R('AR4', y)], f"({R('FU02', y)}/({R('FU03', y)}/100))/({R('AR4', y)}/1000)"), "Two-thirds to four-fifths of the consolidated net figure. The bases differ (bank only against consolidated), so the denominator of FU03 is still unconfirmed.", "0.0%")
frow(18, "8. Bank-only loans", "Reported in the press for December 2025, IDR billion", lambda y: f"={R('PR1', y)}*1000", "", only=["D"])
frow(19, "", "Implied (check 5) minus reported, as % of reported", lambda y: f"=({imp(y)})/({R('PR1', y)}*1000)-1", "Within 0.1%. The share in SF03 is measured against bank-only loans of about IDR1,497 trillion.", "0.00%", only=["D"])
frow(20, "9. MSME ties to the annual report", "KKUB MSME category minus MSME loans in the annual report's bank-only table, IDR billion", lambda y: f"={R('KC12', y)}-{R('AR5', y)}/1000", "Difference under IDR1 billion: the MSME category is the bank's whole MSME book.", "#,##0.0", only=["D"])
frow(21, "10. Sustainability report ties to annual report", "Total assets: sustainability report (trillion) minus annual report, IDR billion", lambda y: g([R('FN02', y), R('AR2', y)], f"{R('FN02', y)}*1000-{R('AR2', y)}/1000"), "Rounding only.", "#,##0.0")
frow(22, "", "Net profit: sustainability report (trillion) minus annual report, IDR billion", lambda y: g([R('FN03', y), R('AR3', y)], f"{R('FN03', y)}*1000-{R('AR3', y)}/1000"), "Rounding only.", "#,##0.0")
frow(23, "11. Ratios against the sustainable share", "Gross NPL, bank only, % (annual report)", lambda y: g([R('FN04', y)], R('FN04', y)), "Context for the analysis stage: NPL falls and the sustainable share falls over the same years. No conclusion is drawn here.", "0.00")
put(ck, 25, 1, "12. Avoided emissions per MWh", bold=True); put(ck, 25, 2, "Emissions avoided ÷ energy generated, for each hydro project in the bond reports")
hdr(ck, 26, ["Project", "Instrument and report", "tCO2e per MWh", "", "", "", "Reading"])
k = 27
for ref in ["IM0", "IM1", "IM2", "IM3", "IM4", "IM5"]:
    x = put(ck, k, 1, f"='SCOPING DATA'!B{ROW[ref]}"); x.font = G
    x = put(ck, k, 2, f"='SCOPING DATA'!C{ROW[ref]}"); x.font = G
    x = put(ck, k, 3, f"='SCOPING DATA'!E{ROW[ref]}/'SCOPING DATA'!D{ROW[ref]}", fmt="0.000"); x.font = G
    for c in (4, 5, 6): put(ck, k, c, None)
    put(ck, k, 7, "The Green Bond figure is about one-eighth of the Sustainability Bond figures. The two reports use different methods." if ref == "IM0" else ""); k += 1
k += 1
put(ck, k, 1, "Green Bond hydro plant: rebuild from the factors cited", bold=True); k += 1
hdr(ck, k, ["", "Step", "Report as of October 2024", "Report as of October 2025", "", "", "Reading"]); k += 1
ef = f"('SCOPING DATA'!D{ROW['EF1']}-'SCOPING DATA'!D{ROW['EF2']})"
steps = [("Difference between the two factors cited, tCO2e per MWh", lambda ref: "=" + ef, "0.00", "Equals the 0.11 per MWh in the table above."),
         ("Factor difference × energy generated, tCO2e", lambda ref: f"={ef}*'SCOPING DATA'!D{ROW[ref]}", "#,##0", ""),
         ("Printed emissions avoided, tCO2e", lambda ref: f"='SCOPING DATA'!E{ROW[ref]}", "#,##0", "The same figure is printed in both reports although the energy figure changed."),
         ("Printed minus rebuilt, tCO2e", lambda ref: f"='SCOPING DATA'!E{ROW[ref]}-{ef}*'SCOPING DATA'!D{ROW[ref]}", "#,##0", "Small in both years. The 2024 figures are a web reading and need a page check before this is relied on.")]
for what, f, fmt, reading in steps:
    put(ck, k, 1, None); put(ck, k, 2, what)
    for col, ref in ((3, "IM0"), (4, "IM1")):
        x = put(ck, k, col, f(ref), fmt=fmt); x.font = G
    for c in (5, 6): put(ck, k, c, None)
    put(ck, k, 7, reading); k += 1
widths(ck, [30, 60, 18, 18, 16, 16, 72]); ck.freeze_panes = "C2"

ir = wb.create_sheet("INSTRUMENT RECORD")
fields = [
 ("Instrument name", "As the issuer names it.", "Sustainability Bond USD", "ESG Repo", "Green Bond I Phase I", "Green Bond I Phase II", "Sustainability Bond IDR Phase I"),
 ("Type", "Green bond; Social bond; Sustainability bond; Sustainability-linked; Repo; Loan facility.", "Sustainability bond", "Repo", "Green bond", "Green bond", "Sustainability bond"),
 ("Year issued", "", "2021", "2022", "2023", "2025", "2025"),
 ("Nominal", "Amount and currency as printed.", "USD300 million", "USD500 million", "IDR5 trillion", "IDR5 trillion", "IDR5 trillion"),
 ("Issue date", "", "19 April 2021", "22 and 25 February 2022", "4 July 2023", "25 March 2025", "19 December 2025"),
 ("Maturity", "Each series.", "19 April 2026", "Not printed (tenor 4 to 5 years)", "A: 4 July 2026; B: 4 July 2028", "A: 5 April 2026; B: 25 March 2028", "A: 29 December 2026; B: 19 December 2028; C: 19 December 2030"),
 ("Series, tenor and coupon", "", "5 years, 2.00%", "Counterparty A USD225 million; B USD275 million", "A: 3 years, 5.80%, IDR1.95 trillion; B: 5 years, 6.10%, IDR3.05 trillion", "A: 370 days, 6.35%; B: 3 years, 6.65%", "A: 370 days, 4.85%; B: 3 years, 5.45%; C: 5 years, 5.95%"),
 ("Oversubscription", "", "8.3 times", "Not printed", "3.7 times (final order book IDR18.70 trillion)", "2.55 times", "3.10 times"),
 ("Framework and rule it follows", "", "Sustainability Bond Framework; ICMA guidelines; ASEAN standards", "Sustainability Bond and ESG Repo Framework", "Green Bond Framework; POJK 60/2017", "Green Bond Framework; POJK 60/2017", "Sustainability Bond Framework 2025 IDR"),
 ("Minimum allocation commitment", "What the issuer promised at issue.", "Not seen", "Not seen", "At least 70% to eligible green activities", "Not read (p. 469)", "Not seen"),
 ("Second-party opinion on framework", "Provider.", "Sustainalytics", "Not seen", "SDGs Hub, University of Indonesia (Sustainability Report 2024 p. 322, web reading)", "Same framework as Phase I", "Not seen"),
 ("Net proceeds", "After issuance costs.", "USD300 million (eq. IDR4,985 billion)", "Not seen", "IDR4,988 billion", "IDR4,993 billion", "Not yet reported"),
 ("Allocation snapshots", "One per report, each with its as-of date. An earlier snapshot is never overwritten. Detail on ALLOCATION HISTORY.", "31 December 2021; 31 October 2025. The 2023 and 2024 reports were not opened", "None found", "October 2024; October 2025. The 2023 report was not opened", "October 2025", "Not yet reported"),
 ("Share allocated at latest snapshot", "", "100%", "Not seen", "100%", "100%", "Not yet reported"),
 ("Allocation by category at latest snapshot", "Category, amount, share. One line each.", "Renewable energy 93 (31%); Clean transportation 15 (5%); Water and wastewater 11 (4%); Sustainable cities 147 (49%); Healthcare 19 (6%); Decent work 15 (5%) (USD million)", "Green 74%; Social 26%", "Renewable energy 2,810 (56%); Natural resources and land use 2,178 (44%) (IDR billion)", "Clean transportation 1,404 (28%); Natural resources and land use 3,589 (72%) (IDR billion)", "Not yet reported"),
 ("Green and social split", "For sustainability instruments, with the as-of date.", "40% and 60% at 31 October 2025 (p. 483). 46% and 54% at 31 December 2021; p. 8 of the 2025 report still prints the 2021 split", "Green 74%; Social 26%", "100% green", "100% green", "Not yet reported"),
 ("New lending or refinancing", "Share refinanced, and the years the refinanced loans were made.", "9% refinanced, 91% financed at 31 October 2025 (chart, p. 483). 60% refinanced at 31 December 2021, loans from 2019 and 2020 (web reading)", "Not seen", "100% refinanced. Renewable energy: loans from 2023. Land use: loans from 2019 and 2023", "Refinanced and financed. Clean transportation: 2024 and 2025. Land use: 2023 to 2025", "Not yet reported"),
 ("Impact indicators", "Indicator, figure, unit, per project where given, with the as-of date.", "October 2025: four hydro plants, 18, 6, 10 and 21 MW (further pages not read). December 2021: geothermal, 672 MW own-operated, about 1,804,071 tonnes CO2 per year (web reading)", "Not seen", "Hydro: 524,218 MWh per year; at least 58,364 tCO2e avoided per year; about 123,316 houses. Palm oil: certified (ISPO/RSPO); the 2024 report gives 19 operations and 142,805 hectares (web reading)", "1,990 electric vehicles; about 2,388 tCO2e per year; battery plant 10,000 MWh per year, 32.6 million cells. Palm oil: certified, no figure", "Not yet reported"),
 ("External review of the report", "Reviewer, date, type, conclusion, exceptions.", "Sustainalytics annual review, 13 April 2022: limited assurance, no site visits, conformance stated, no exceptions listed (web reading). Later reviews not opened", "Not seen", "SDGs Hub, University of Indonesia; review dated 24 December 2024 for the 2024 report (web reading)", "Not read", "Not yet reported"),
 ("Source and page", "", SRC + ", p. 8, 210, 211, 482 to 484; Sustainability Bond Report 2022", SRC + ", p. 8, 210, 211", SRC + ", p. 8, 210, 212, 457 to 460; Sustainability Report 2024 p. 319 to 333", SRC + ", p. 8, 210, 470, 471", SRC + ", p. 8, 210, 212, 213"),
]
hdr(ir, 1, ["Field", "How to record", "Example 1", "Example 2", "Example 3", "Example 4", "Example 5"])
for i, f in enumerate(fields, 2):
    for c, v in enumerate(f, 1): put(ir, i, c, v, bold=(c == 1), color="0000FF" if c >= 3 else "000000", fill=YEL if c >= 3 else None)
n = len(fields) + 3
put(ir, n, 1, "The five examples are Bank Mandiri's instruments. A sixth, the Sustainability-Linked Term Loan Facility for Overseas Branches (USD339 million, 2025), is a borrowing linked to targets and has no use-of-proceeds allocation. 'Not seen' means the sources read did not print it. Instruments the bank only arranges for other issuers are out of scope.", italic=True)
ir.merge_cells(start_row=n, start_column=1, end_row=n, end_column=7); ir.row_dimensions[n].height = 48
widths(ir, [28, 34, 40, 26, 40, 36, 30]); ir.freeze_panes = "C2"

ah = wb.create_sheet("ALLOCATION HISTORY")
hdr(ah, 1, ["Instrument", "Source", "As of", "Category", "Financed or refinanced (loan years)", "Amount", "Unit", "Share printed", "Share calculated", "How read"])
WEB = "Web reading, page not checked"; PCK = "Local file, page-checked"
SNAP = [
 ("Sustainability Bond USD (2021)", "Sustainability Bond Report 2022, p. 4", "31 December 2021", "USD million", 300, WEB,
  [("Renewable energy (geothermal)", "Financed (2021)", 105, 0.35), ("Sustainable water and wastewater management", "Refinanced (2020)", 34, 0.11), ("Healthcare", "Refinanced (2019)", 50, 0.17),
   ("Gender equality (women-owned micro lending)", "Refinanced (2019)", 68, 0.23), ("Decent work and economic growth", "Financed and refinanced (2021 and 2019)", 28, 0.09), ("Sustainable cities and communities (affordable housing)", "Refinanced (2019)", 14, 0.05)],
  "Printed split: green 46% (USD139 million), social 54% (USD161 million). A chart prints 60% and 40%; the 2022 annual review's figures fit 60% refinanced. The rows add to 299."),
 ("Sustainability Bond USD (2021)", "Sustainability Report 2025, p. 482, 483", "31 October 2025", "USD million", 300, PCK,
  [("Renewable energy (hydro)", "Financed and refinanced (2020 to 2024)", 93, 0.31), ("Clean transportation", "Financed and refinanced (2020, 2022, 2023)", 15, 0.05), ("Sustainable water and wastewater management", "Financed (2023)", 11, 0.04),
   ("Sustainable cities and communities", "Financed (2022 to 2025)", 147, 0.49), ("Healthcare", "Financed and refinanced (2019, 2020, 2021, 2023)", 19, 0.06), ("Decent work and economic growth", "Financed (2022 to 2025)", 15, 0.05)],
  "Printed split: green 40% (USD119 million), social 60% (USD181 million); refinanced 9%, financed 91%. Geothermal and gender equality, 58% of the December 2021 allocation, no longer appear."),
 ("Green Bond I Phase I (2023)", "Sustainability Report 2024, p. 327", "October 2024", "IDR billion", 4988, WEB,
  [("Renewable energy (hydro)", "Refinanced (2023)", 3030, 0.61), ("Natural resources and land use (certified palm oil)", "Refinanced (2019, 2023)", 1958, 0.39)], ""),
 ("Green Bond I Phase I (2023)", "Sustainability Report 2025, p. 458", "October 2025", "IDR billion", 4988, PCK,
  [("Renewable energy (hydro)", "Refinanced (2023)", 2810, 0.56), ("Natural resources and land use (certified palm oil)", "Refinanced (2019, 2023)", 2178, 0.44)],
  "IDR220 billion moved from renewable energy to certified palm oil between the two reports."),
 ("Green Bond I Phase II (2025)", "Sustainability Report 2025, p. 470", "October 2025", "IDR billion", 4993, PCK,
  [("Clean transportation (electric vehicles, battery cells)", "Refinanced and financed (2024, 2025)", 1404, 0.28), ("Natural resources and land use (certified palm oil)", "Refinanced and financed (2023 to 2025)", 3589, 0.72)], ""),
]
r = 2
for inst, source, asof, unit, total, how, lines, note in SNAP:
    first = r
    tot_row = first + len(lines) + 1
    for cat_, fr, amt, sh in lines:
        put(ah, r, 1, inst); put(ah, r, 2, source); put(ah, r, 3, asof); put(ah, r, 4, cat_); put(ah, r, 5, fr)
        put(ah, r, 6, amt, color="0000FF", fill=YEL, fmt="#,##0"); put(ah, r, 7, unit); put(ah, r, 8, sh, color="0000FF", fill=YEL, fmt="0%")
        put(ah, r, 9, f"=F{r}/$F${tot_row}", fmt="0.0%"); put(ah, r, 10, how); r += 1
    put(ah, r, 4, "Sum of rows", bold=True); put(ah, r, 6, f"=SUM(F{first}:F{r-1})", fmt="#,##0", bold=True); put(ah, r, 7, unit); put(ah, r, 8, f"=SUM(H{first}:H{r-1})", fmt="0%"); r += 1
    put(ah, r, 4, "Printed total", bold=True); put(ah, r, 6, total, color="0000FF", fill=YEL, fmt="#,##0"); put(ah, r, 7, unit); r += 1
    put(ah, r, 4, "Sum minus printed total", bold=True); put(ah, r, 6, f"=F{r-2}-F{r-1}", fmt="#,##0;-#,##0;0"); put(ah, r, 7, unit); r += 1
    if note:
        put(ah, r, 4, note, italic=True); ah.merge_cells(start_row=r, start_column=4, end_row=r, end_column=10); ah.row_dimensions[r].height = 30; r += 1
    r += 1
widths(ah, [30, 38, 18, 48, 40, 12, 12, 12, 14, 30]); ah.freeze_panes = "D2"

FOUND = {'DD01': 'Sustainability Bond: a report and a review are listed for each of 2022, 2023, 2024 and 2025; only 2022 was opened. Green Bond: a 2023 report is listed; the 2024 and 2025 reports are printed inside the sustainability reports. ESG Repo: no report found.', 'DD02': 'Sustainalytics annual review, 13 April 2022: limited assurance, no site visits, conformance stated, no exceptions listed. SDGs Hub, University of Indonesia reviewed the green bond report (24 December 2024) and is also named as the opinion provider on the framework (Sustainability Report 2024 p. 322, 331). All web reading.', 'DD03': '2021 bond: 60% refinanced at December 2021 with loans from 2019 and 2020; 9% refinanced at October 2025. Green Bond Phase I: 100% refinanced. No look-back limit found in the 2022 report.', 'DD04': 'Partly explained. The green bond report cites two factors, 0.95 and 0.84 tCO2e per MWh, and the result equals their difference times the energy generated. The same 58,364 tCO2e is printed for 533,038 MWh (2024) and 524,218 MWh (2025). See CHECKS 12.', 'DD05': 'The December 2021 allocation gives a project type and capacity (geothermal, 672 MW own-operated and 1,205 MW joint operation). No project is named in any report read.', 'DD06': 'The 2024 green bond report gives 19 certified operations (14 ISPO, 5 RSPO) and 142,805 hectares (web reading). The bond allocation to certified palm oil rose by IDR220 billion between October 2024 and October 2025.', 'DD07': "Not run. Context only: the press reports the corporate segment's mining services portfolio at IDR86 trillion, September 2025.", 'DD08': 'Not run.', 'DD09': 'Not run.', 'DD10': 'Not run.', 'DD11': 'The green and social figures follow the same category grouping in 2022, 2023, 2024 and 2025 (CHECKS 2). Earlier years not read.', 'DD12': "PT Sucofindo, AA1000AS v3 Type 2, statement dated 23 February 2026. Scope: GRI 404, 405, 413 and 418. The sustainable financing figures are not in scope (Sustainability Report 2025 p. 449, 450, read from the page image). The 2024 statement's scope also excludes them (web reading)."}
dd = wb.create_sheet("DUE DILIGENCE")
hdr(dd, 1, ["Check ID", "Question", "Where to look (ranked)", "What to record", "Why it matters for Mandiri (from scoping)", "Found so far (12 November 2026)"])
DDL = [
 ("DD01", "Is there an allocation report and an impact report for every labelled instrument, for every year since issue?", "1. Issuer's investor relations pages. 2. Stock exchange disclosures.", "Report title, year, link, date retrieved. Missing years.", "The website lists Sustainability Bond Reports for 2022 to 2025. The ESG Repo has no report on the pages read."),
 ("DD02", "Who reviewed each report, and did the reviewer note any exception?", "1. The review letter itself. 2. Reviewer's website.", "Reviewer, type of review, conclusion in the reviewer's words, exceptions.", "Sustainalytics for the 2021 bond; SDGs Hub University of Indonesia for Green Bond Phase I."),
 ("DD03", "How much of the proceeds refinanced existing loans, and how old were those loans?", "The allocation report.", "Share refinanced; earliest loan year; whether the framework sets a look-back limit.", "Green Bond Phase I is 100% refinancing, including loans from 2019, four years before issue."),
 ("DD04", "Do the impact figures hold together across reports?", "Impact reports; grid emission factors published by the energy ministry.", "tCO2e per MWh implied by each project; the factor and method the report cites.", "0.11 for the Green Bond hydro plant against 0.81 to 0.95 for the Sustainability Bond hydro plants (CHECKS 12)."),
 ("DD05", "Can the named or described projects be found, and are they operating?", "1. Energy ministry and PLN lists of power plants. 2. Company announcements.", "Project name, capacity, status, source. 'Not identifiable' when the report gives no name.", "The reports describe projects by type and capacity, not by name."),
 ("DD06", "What is behind the largest green category?", "1. ISPO and RSPO member and certificate lists. 2. The bank's own table of certified customers.", "Share of the category that is certified; trend.", "Land use is about 70% of the green book. Certified palm oil loans fall while the category grows (CHECKS 4)."),
 ("DD07", "What fossil fuel financing do outside trackers report for the bank in the window?", "1. Syndicated loan and bond records cited by the tracker. 2. NGO trackers. 3. Major news outlets.", "Deal, date, amount, bank's role, tracker and its source. Always 'reported by'.", "Trackers report the 2023 Adaro smelter and coal plant loan and give totals for coal lending. The bank prints no rupiah figure for coal (PO03)."),
 ("DD08", "Has the bank responded publicly to those reports?", "Bank statements; press coverage quoting the bank.", "The response, date, source.", "Needed for balance before anything adverse is shown."),
 ("DD09", "Any regulator sanction or enforcement on the bank related to lending or disclosure?", "1. OJK announcements. 2. Stock exchange notices.", "Action, date, source. 'None found' with the date searched.", ""),
 ("DD10", "Any litigation or formal complaint about the bank's financing?", "1. Court records. 2. Filings published by the parties. 3. Major news outlets.", "Case, forum, status, source. Never a conclusion about merits.", "Not yet searched for Mandiri."),
 ("DD11", "Which classification rule was in force for each year, and did the bank change its own definitions?", "OJK publications; the bank's framework documents.", "Rule and version by year; any restatement.", "Green taxonomy 2022, sustainable finance taxonomy 2024 and 2025; the bank's own framework dates from 2024."),
 ("DD12", "Does the bank's sustainability report carry external assurance, and does it cover the financing figures?", "The assurance statement in the report.", "Provider, level, whether sustainable financing figures are in scope.", "Not yet read for Mandiri."),
]
for i, d in enumerate(DDL, 2):
    for c, v in enumerate(d, 1): put(dd, i, c, v, bold=(c == 1))
    put(dd, i, 6, FOUND[d[0]])
n = len(DDL) + 3
for t in ["Rules for this layer", "1. It is stored separately from disclosure data and never overwrites a disclosed figure.",
          "2. Sources rank: regulator, court and official registry; then the issuer's own documents; then major news outlets; then NGO reports. The rank is shown with every item.",
          "3. Every item carries its link, publisher, publication date, date retrieved and a short quote. Wording is 'reported by', not a statement of fact.",
          "4. A saved copy of each source is kept, because pages change.", "5. Anything adverse about a named company is reviewed by a person before it is shown publicly."]:
    put(dd, n, 1, t, bold=t.startswith("Rules")); dd.merge_cells(start_row=n, start_column=1, end_row=n, end_column=6); n += 1
widths(dd, [9, 44, 40, 40, 50, 62]); dd.freeze_panes = "B2"

fd = wb.create_sheet("FINDINGS")
hdr(fd, 1, ["No.", "What the report shows", "Pages", "What it means for the dataset"])
FND = [
 ("1", "The twelve categories for 2024 add up to 292,007, but the printed total is 292,507.", "406, 407", "Rule in SF01: categories must add up; if not, record both and mark Low. See CHECKS 1."),
 ("2", "MSME for 2023 is 126,101 in the category table and 125,488 in the MSME breakdown on the same page.", "407", "Rule: the category table is the source for KC12."),
 ("3", "The share of sustainable financing is 22.32 and 24.30 on one page and 22.31 and 24.32 on the next.", "406, 407", "Rule in SF03: record the data-table figure and note the other."),
 ("4", "Green Bond Phase I and II are listed as '5' under the unit 'IDR billion'. The amount is IDR5 trillion.", "408", "Rule: record units as printed and flag; instrument amounts come from the instrument pages."),
 ("5", "Certified palm oil loan balances are printed in 'IDR million' (67,964). With 199 corporate and commercial debtors the figure reads as IDR billion.", "408", "Rule in SF07: record the unit as printed and the suspected unit in Notes. Reviewer to confirm."),
 ("6", "The oversubscription of 2.55 times is given for Green Bond Phase II on one page and for the Sustainability Bond IDR on another, which elsewhere shows 3.10 times.", "210, 212", "Instrument fields come from the instrument table; text that disagrees is noted."),
 ("7", "Electric vehicle financing is IDR1.8 trillion in the text and 1,282 billion in the data table.", "208, 214, 408", "Rule in section C: record the data-table figure and note the other, with the basis (outstanding or disbursed)."),
 ("8", "The printed green portfolio equals categories 1 to 10. 'Other environmentally friendly activities' (9,557) sits in the social portfolio with MSME.", "9, 203, 406, 407", "Green and social are recorded as printed and never built from categories. See CHECKS 2."),
 ("9", "Avoided emissions per MWh are about 0.11 for the Green Bond hydro plant and 0.81 to 0.95 for the Sustainability Bond hydro plants.", "459, 484", "Impact figures are recorded per project with the method note. See CHECKS 12 and DD04."),
 ("10", "Certified palm oil loans fall from 97,309 to 67,964 while the land use category rises from 102,413 to 115,662.", "406, 408", "SF07 is in the core set. See CHECKS 4 and DD06."),
 ("11", "All Green Bond Phase I proceeds refinanced existing loans, some made in 2019.", "458", "Instrument record has 'new lending or refinancing' with loan years. See DD03."),
 ("12", "Financed emissions columns labelled 2023, 2024 and 2025 use financing data from the December before.", "165", "Rule in section E: record under the column year and write the data year in Notes."),
 ("13", "Sustainable financing grows every year, but its share of total loans falls: 24.3%, 22.3%, 21.1%.", "406", "Both the amount and the share are datapoints. See CHECKS 5."),
 ("14", "The 2021 Sustainability Bond is 46% green and 54% social in the summary, and 40% green and 60% social in its allocation report.", "8, 483", "Explained by finding 15: the summary page still prints the December 2021 split."),
 ("15", "The 2021 Sustainability Bond's allocation was replaced between reports. December 2021: geothermal 105, women-owned micro lending 68, healthcare 50. October 2025: sustainable cities 147, hydro 93; geothermal and gender equality are gone.", "482, 483; Sustainability Bond Report 2022 p. 4 (web reading)", "Allocation is a snapshot with an as-of date; each report adds one. New sheet ALLOCATION HISTORY."),
 ("16", "Green Bond Phase I: renewable energy fell from 3,030 to 2,810 and certified palm oil rose from 1,958 to 2,178 between October 2024 and October 2025.", "458; Sustainability Report 2024 p. 327 (web reading)", "Same rule as finding 15. See DD06."),
 ("17", "The green bond hydro figure is built from the difference of two factors (0.95 and 0.84). The same 58,364 tCO2e is printed in 2024 and 2025 although the energy figure changed.", "459; Sustainability Report 2024 p. 328 (web reading)", "Impact indicators carry their as-of date and the method cited. See CHECKS 12."),
 ("18", "'Sustainable funding' was the amount raised in the year in the 2024 report (18,000; 5,000; 12,454) and is the amount outstanding in the 2025 report (28,341; 17,876; 17,318).", "406; Sustainability Report 2024 p. 283 (web reading)", "Rule added to FU01: write the basis in Notes."),
 ("19", "Prior-year figures change between reports: coal financed emissions for 2024 are 0.62 in the 2024 report and 0.63 in the 2025 report; power generation for 2023 is 2.40 and 2.38.", "411; Sustainability Report 2024 p. 286 to 288 (web reading)", "General rule 4: the later report's figure is recorded, the earlier kept in Notes."),
 ("20", "Green buildings go from 16 in 2022 to 6,612 in 2023.", "406; Sustainability Report 2024 p. 283 (web reading)", "A step this size points to reclassification. Reviewer to check the 2023 report's explanation before the series is used."),
 ("21", "The assurance statement covers training, diversity, local communities and customer privacy. The sustainable financing figures are outside its scope.", "449, 450", "DD12 answered. The financing figures in this dataset are unassured company figures and should be labelled so."),
 ("22", "The annual report's highlight pages print consolidated loans only. Bank-only loans of IDR1,497 trillion come from the press and agree with the figure implied by SF01 and SF03.", "Annual Report 2025 p. 17, 34 (web reading); press", "FN01 rule: Not disclosed when only the consolidated figure is printed; press figure in Notes. See CHECKS 8."),
 ("23", "The MSME category equals the MSME line of the annual report's bank-only asset quality table (140,072 against 140,071.8).", "407; Annual Report 2025 p. 405 (web reading)", "The MSME category is the bank's whole MSME book, not a selected part. Relevant to how 'social' is read. See CHECKS 9."),
]
for i, d in enumerate(FND, 2):
    for c, v in enumerate(d, 1): put(fd, i, c, v, bold=(c == 1))
widths(fd, [6, 78, 30, 70])

op = wb.create_sheet("DECISIONS")
hdr(op, 1, ["No.", "Decision", "Outcome", "Status"])
OPN = [
 ("1", "57 datapoints, or the core set?", "All datapoints kept for the Mandiri pilot. FN08 (mining sector loans) added as a consequence of decision 2.", "Agreed 12 November 2026"),
 ("2", "Coal exposure (PO03) is not printed by Mandiri. Use mining-sector loans as a stand-in?", "No. PO03 stays 'Not disclosed'. Mining is recorded under FN08 and always labelled mining.", "Agreed 12 November 2026"),
 ("3", "Units: record as printed, or correct obvious errors?", "Record as printed, suspected unit in Notes, reviewer corrects. General rule 1 on READ ME.", "Agreed 12 November 2026"),
 ("4", "Next reading: annual report 2025, sustainability report 2022, bond reports.", "Done in part. Read: Annual Report 2025 (highlights and one section), Sustainability Report 2024, Sustainability Bond Report 2022, Sustainalytics review 2022. Not opened: Sustainability Report 2022 and the other bond reports. See SOURCES.", "Agreed 12 November 2026; partly complete"),
 ("5", "Bank only or consolidated?", "Bank only for the lending book; consolidated only for total assets and profit. Applied as recommended.", "Assumed. Say if you disagree"),
 ("6", "Instruments the bank arranges for others?", "Out of scope. Only instruments where the bank is the issuer or borrower. Applied as recommended.", "Assumed. Say if you disagree"),
 ("7", "How to get the documents that could not be opened (2020 and 2021 columns, loans by sector, later bond reports)?", "Either attach the PDFs here, or approve loading them through the ingest job by link. Nothing has been ingested.", "Open"),
]
for i, d in enumerate(OPN, 2):
    for c, v in enumerate(d, 1): put(op, i, c, v, bold=(c == 1), color="0000FF" if (c == 4 and d[3] == "Open") else "000000", fill=YEL if (c == 4 and d[3] == "Open") else None)
widths(op, [6, 62, 86, 34])

so = wb.create_sheet("SOURCES")
hdr(so, 1, ["Document", "Publisher", "Link", "How read", "Used for"])
B = "https://www.bankmandiri.co.id/documents/38265486/"
SRCS = [
 ("Sustainability Report 2025", "Bank Mandiri", "https://bankmandiri.co.id/documents/20143/572643040/Final_SR+Bank+Mandiri+2025+-+English_Medium.pdf/8b05cde2-44df-2a29-585d-9cccfaf0e30a?t=1782995503475", "Local file, page-checked", "Most datapoints; 2023 to 2025 columns; instruments; allocation at October 2025; assurance scope"),
 ("Sustainability Report 2024", "Bank Mandiri; copy hosted by BankTrack", "https://www.banktrack.org/download/sustainability_report_2024_3", "Web reading, pages 2 to 57 and 279 to 333", "2022 column; green bond allocation at October 2024; prior-year figures; 2024 assurance scope"),
 ("Annual Report 2025", "Bank Mandiri", B + "0/%5BFINAL+-+2904%5D+ANNUAL+REPORT+BMRI+2025+%281%29.pdf/da87ca86-a02b-f394-b2e4-1ff3f268c0ee?t=1777514285182", "Web reading, pages 1 to 38 and 385 to 421. The loans note was not reached", "Key figures and ratios 2021 to 2025; bank-only MSME line"),
 ("Sustainability Bond Report 2022", "Bank Mandiri", B + "0/Bank+Mandiri+Sustainability+Bond+Report+2022.pdf/f8add340-cbb9-3a49-e125-3b255d09a312?t=1650521571569", "Web reading", "Allocation and impact at 31 December 2021"),
 ("Annual Review of the Sustainability Bond, 13 April 2022", "Sustainalytics", "https://mstar-sustops-cdn-mainwebsite-s3.s3.amazonaws.com/docs/default-source/spos/bank-mandiri_annual_review.pdf", "Web reading", "Reviewer's conclusion and caveats"),
 ("Investor relations page: Sustainability Bond", "Bank Mandiri", "https://bankmandiri.co.id/en/web/ir/sustainability-bond", "Web page", "List of bond reports and reviews, 2022 to 2025"),
 ("ESG reports page", "Bank Mandiri", "https://www.bankmandiri.co.id/en/esg-sustainability-report", "Web page", "Links to sustainability reports 2018 to 2025"),
 ("ESG other reports page", "Bank Mandiri", "https://www.bankmandiri.co.id/en/esg-other-report", "Web page", "Links to frameworks and the Green Bond Report 2023"),
 ("Annual reports page", "Bank Mandiri", "https://www.bankmandiri.co.id/en/web/ir/annual-reports", "Web page", "Links to annual reports 2020 to 2025"),
 ("Sustainability Report 2022", "Bank Mandiri", "https://bankmandiri.co.id/documents/20143/120927752/SR+Mandiri+Mar20b.pdf/afaf33df-ca83-e350-78a5-e99969af5d11?t=1679320769763", "Not opened: link refused in this session", "Needed for the 2020 and 2021 columns"),
 ("Sustainability Report 2021", "Bank Mandiri", B + "0/Sustainability+Report+Bank+Mandiri+2021+-+June+2022+-+lowres+%281%29.pdf/0d5fdc19-0160-2bc6-31b5-0014522c701b?t=1664252120461", "Not opened: link refused in this session", "Alternative source for 2019 to 2021"),
 ("Green Bond Report 2023", "Bank Mandiri", "https://bankmandiri.co.id/documents/20143/120927752/Bank+Mandiri+Green+Bond+Report+2023+-+English.pdf/9ea1b429-7858-2536-b845-02dc7a19b6e7?t=1708523801132", "Not opened: link refused in this session", "First allocation snapshot of Green Bond Phase I"),
 ("Sustainability Bond Report 2023", "Bank Mandiri", B + "0/Bank+Mandiri+Sustainability+Bond+Report+2023.pdf/0979a1e0-9929-c665-371a-d5d9c10d906c?t=1690184285247", "Not opened: link refused in this session", "Allocation snapshot between 2021 and 2025"),
 ("Sustainability Bond Report 2024", "Bank Mandiri", B + "271063758/Bank+Mandiri+Sustainability+Bond+Report+2024.pdf/ff8289e9-119e-851b-9c2c-600829bd1da7?t=1711028465501", "Not opened: link refused in this session", "Allocation snapshot between 2021 and 2025"),
 ("Sustainability Bond Report 2025, Annual Review", "Bank Mandiri", B + "429715132/Bank+Mandiri+Sustainability+Bond+Report+2025+-+Annual+Review.pdf/6ae1f1dc-81fc-4dda-ff91-11e71affef53?t=1742293362529", "Not opened: link refused in this session", "Latest reviewer conclusion"),
 ("Bank-only loans IDR1,497 trillion, December 2025", "CNBC Indonesia, 5 February 2026", "https://www.cnbcindonesia.com/market/20260205165950-17-708571/bocoran-target-bisnis-bank-mandiri--bmri--tahun-ini", "Press, search result text", "FN01; CHECKS 8"),
 ("Consolidated loans IDR1,895 trillion, bank only IDR1,497 trillion", "IQPlus via BCA Sekuritas, 6 February 2026", "https://bcasekuritas.co.id/en/latest-news/news/kredit-bank-mandiri-tembus-rp1895-triliun-hingga-desember-2025", "Press, search result text", "FN01; CHECKS 8"),
 ("Corporate segment: mining services IDR86 trillion, September 2025", "Bisnis, 1 December 2025", "https://finansial.bisnis.com/read/20251201/90/1933155/kredit-korporasi-bank-mandiri-bmri-rp557-triliun-sumbang-32-dari-total", "Press, search result text", "Context for FN08 and DD07"),
 ("Sustainable financing IDR228.8 trillion, 24.5% of bank-only loans; green IDR106.4 trillion, December 2022", "Bisnis, 15 March 2023", "https://finansial.bisnis.com/read/20230315/90/1637494/dukung-transisi-energi-pembiayaan-hijau-bank-mandiri-capai-rp106-triliun", "Press, search result text", "Agrees with the 2022 column"),
 ("Sustainable financing IDR187.4 trillion, 23%, September 2021; IDR157 trillion, 20.9%, September 2020", "Kontan, 7 December 2021", "https://keuangan.kontan.co.id/news/bank-mandiri-catat-pertumbuhan-1936-yoy-pembiayaan-sektor-berkelanjutan", "Press, search result text", "Only figures found for 2020 and 2021"),
 ("Sustainable financing IDR156.8 trillion, 20.9%, September 2020", "Kontan, 12 January 2021", "https://keuangan.kontan.co.id/news/pembiayaan-berkelanjutan-bank-mandiri-sudah-tembus-rp-1568-triliun", "Press, search result text", "Only figures found for 2020"),
 ("Green lending IDR148.19 trillion, 20.4%, 2019", "Bisnis, 4 February 2020", "https://finansial.bisnis.com/read/20200204/90/1197324/2019-bank-mandiri-kucurkan-kredit-hijau-rp14819-triliun-", "Press, search result text", "Context before the window"),
]
for i, (doc, pub, url, how, use) in enumerate(SRCS, 2):
    put(so, i, 1, doc, bold=True); put(so, i, 2, pub)
    x = put(so, i, 3, url); x.hyperlink = url; x.font = Font(name=F, size=10, color="0563C1", underline="single")
    y = put(so, i, 4, how); put(so, i, 5, use)
    if how.startswith("Not opened"): y.fill = PatternFill("solid", fgColor="FCE5CD")
n = len(SRCS) + 3
put(so, n, 1, "All links retrieved 12 November 2026. 'Web reading' means the text came through a web reader and the page was not checked against the file. 'Press, search result text' means the figure was read from the search result's extract of the article.", italic=True)
so.merge_cells(start_row=n, start_column=1, end_row=n, end_column=5); so.row_dimensions[n].height = 30
widths(so, [52, 30, 70, 40, 52])

for w in wb.worksheets:
    w.sheet_view.showGridLines = False
order = ["READ ME", "DATAPOINTS", "INSTRUMENT RECORD", "ALLOCATION HISTORY", "SCOPING DATA", "CHECKS", "DUE DILIGENCE", "FINDINGS", "DECISIONS", "SOURCES"]
wb._sheets = [wb[n_] for n_ in order]
wb.save("SANARA_Green_Financing_Datapoints_v0.2.xlsx"); print("saved", N_DP, "datapoints")
