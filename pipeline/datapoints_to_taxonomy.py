"""Convert the QC team's Datapoints Methodology workbook (MASTER DATAPOINTS sheet) into the taxonomy workbook
that taxonomy_import.py reads. The methodology file stays the thing the sustainability team edits; this is the bridge.

  python3 -I pipeline/datapoints_to_taxonomy.py methodology.xlsx --version 1.0 [--out taxonomy/SANARA_Indicator_Taxonomy.xlsx]

Mapping (methodology column -> taxonomy column)
  Datapoint ID            -> indicator_id (as is: G01, J04a ...)
  Datapoint               -> label_en
  Category                -> pillar  (General disclosure = D, Worker attribute = W)
  Worker Priority Attribute -> theme
  Definition              -> definition
  How to Score / Record   -> scoring_rule  (goes verbatim into the extraction prompt)
  Result Type             -> value_type (Y/N = boolean, Number = numeric, Category = categorical, Text = text)
  Unit of Measurement     -> unit_allowed (numeric) ; Allowed Values -> unit_allowed (categorical, split on /)
  Allowed Values          -> allowed_values
  Scope                   -> scope
  Typical Reference       -> typical_reference, plus gri / pojk51 parsed out of it
  Search Keywords (ID/EN) -> keywords_id (split on ';'; the one mixed list, as the team wrote it)
"""
import argparse, os, re, sys, datetime as dt
from openpyxl import load_workbook, Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
sys.path.insert(0, os.path.dirname(__file__))
from make_taxonomy_xlsx import COLS as BASE_COLS, HDR_FILL, HDR_FONT, INPUT_FONT, INPUT_FILL, BODY_FONT  # noqa: E402

COLS = [c for c in BASE_COLS if c[0] not in ("status", "owner", "changed_at")] + [
    ("theme", 18, True), ("scope", 14, True), ("allowed_values", 24, True), ("scoring_rule", 60, True),
    ("typical_reference", 24, True), ("status", 10, True), ("owner", 14, True), ("changed_at", 12, True),
]
VT = {"y/n": "boolean", "number": "numeric", "category": "categorical", "text": "text"}
PILLAR = {"general disclosure": "D", "worker attribute": "W"}
EN_HINT = re.compile(r"^[A-Za-z0-9 /&().'-]+$")
ID_WORDS = re.compile(r"\b(dan|yang|per|jumlah|rasio|tingkat|karyawan|pekerja|laporan|pelatihan|hijau|upah|cuti|unit|kerja|"
                      r"program|sertifikasi|sanksi|indeks|skor|definisi|jabatan|posisi|peserta|relawan|survei|kecelakaan|jam)\b", re.I)


def norm(v): return "" if v is None else str(v).strip()


def split_keywords(s):
    kid, ken = [], []
    for k in [x.strip() for x in re.split(r"[;]", norm(s)) if x.strip()]:
        if EN_HINT.match(k) and not ID_WORDS.search(k) and not re.search(r"(an|kan|nya)$", k.split()[-1]) or k.isupper():
            ken.append(k)
        else:
            kid.append(k)
    return kid, ken


def refs(s):
    gri = re.findall(r"GRI\s*([0-9]{1,3}-[0-9]{1,2})", s)
    pojk = ["51/2017"] if re.search(r"POJK\s*51", s) else []
    return gri, pojk


def convert(src):
    ws = load_workbook(src, data_only=True)["MASTER DATAPOINTS"]
    hdr_row = next(i for i, r in enumerate(ws.iter_rows(min_row=1, max_row=5, values_only=True), start=1) if r and r[0] == "Datapoint ID")
    hdr = [norm(c) for c in next(ws.iter_rows(min_row=hdr_row, max_row=hdr_row, values_only=True))]
    H = {h: i for i, h in enumerate(hdr) if h}
    rows = []
    for r in ws.iter_rows(min_row=hdr_row + 1, values_only=True):
        if not r or not norm(r[H["Datapoint ID"]]): continue
        g = lambda h: norm(r[H[h]]) if h in H else ""
        vt = VT.get(g("Result Type").lower())
        if not vt: sys.exit(f"{g('Datapoint ID')}: unknown Result Type {g('Result Type')!r}")
        kid = [x.strip() for x in g("Search Keywords (ID / EN)").split(";") if x.strip()]; ken = []
        gri, pojk = refs(g("Typical Reference"))
        unit = g("Unit of Measurement")
        if vt == "categorical":
            unit_allowed = " | ".join(x.strip() for x in re.split(r"\s*/\s*", g("Allowed Values")) if x.strip())
        elif vt == "numeric":
            unit_allowed = unit
        else:
            unit_allowed = ""
        rows.append({
            "indicator_id": g("Datapoint ID"), "label_en": g("Datapoint"), "label_id": "",
            "pillar": PILLAR.get(g("Category").lower(), "W"), "value_type": vt,
            "unit_allowed": unit_allowed, "multiplier_words": "ribu | juta | miliar | triliun | thousand | million | billion" if vt == "numeric" else "",
            "definition": g("Definition"), "boundary_rule": g("Scope"),
            "period_rule": "Value for the requested reporting year; year-end figures where the datapoint is a headcount.",
            "keywords_id": " | ".join(kid), "keywords_en": " | ".join(ken), "negative_keywords": "",
            "gri": " | ".join(gri), "pojk51": " | ".join(pojk), "pspk": "", "tcfd": "", "issb": "",
            "example_quote_1": "", "example_quote_2": "", "extraction_notes": g("How to Score / Record"), "qc_notes": "",
            "theme": g("Worker Priority Attribute").replace("—", "").strip(), "scope": g("Scope"),
            "allowed_values": g("Allowed Values"), "scoring_rule": g("How to Score / Record"),
            "typical_reference": g("Typical Reference"), "status": "active", "owner": "QC team",
            "changed_at": dt.date.today().isoformat(),
        })
    return rows


def write(rows, out, version, src_name):
    wb = Workbook(); rd = wb.active; rd.title = "README"
    lines = [("SANARA Intelligence — Indicator Taxonomy", True),
             (f"Version {version} · generated {dt.date.today()} from {src_name} (MASTER DATAPOINTS)", False), ("", False),
             ("This workbook is generated from the Datapoints Methodology file. Edit the methodology file, then re-run "
              "pipeline/datapoints_to_taxonomy.py and taxonomy_import.py. Do not edit this file by hand.", False),
             ("scoring_rule and extraction_notes are the 'How to Score / Record' text and go verbatim into the extraction prompt.", False)]
    for i, (t, b) in enumerate(lines, start=1):
        c = rd.cell(row=i, column=1, value=t); c.font = Font(name="Arial", bold=b, size=12 if i == 1 else 10)
    rd.column_dimensions["A"].width = 120
    ws = wb.create_sheet("Indicators")
    for j, (h, w, _) in enumerate(COLS, start=1):
        c = ws.cell(row=1, column=j, value=h); c.font = HDR_FONT; c.fill = HDR_FILL
        c.alignment = Alignment(vertical="center", wrap_text=True); ws.column_dimensions[get_column_letter(j)].width = w
    for i, row in enumerate(rows, start=2):
        for j, (h, _, is_input) in enumerate(COLS, start=1):
            c = ws.cell(row=i, column=j, value=row.get(h, ""))
            c.font = INPUT_FONT if is_input else BODY_FONT
            if is_input: c.fill = INPUT_FILL
            c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[i].height = 70
    ws.freeze_panes = "C2"
    ref = wb.create_sheet("Reference")
    for j, h in enumerate(["pillar", "pillar_name", "value_type", "", "status"], start=1):
        c = ref.cell(row=1, column=j, value=h); c.font = HDR_FONT; c.fill = HDR_FILL
    for i, (p, n) in enumerate([("D", "General disclosure"), ("W", "Worker attribute"), ("E", "Environment (retired set)"),
                                ("S", "Social (retired set)"), ("G", "Governance (retired set)"), ("X", "Cross-cutting (retired set)")], start=2):
        ref[f"A{i}"], ref[f"B{i}"] = p, n
    for i, v in enumerate(["numeric", "boolean", "text", "categorical"], start=2): ref[f"C{i}"] = v
    for i, v in enumerate(["active", "draft", "retired"], start=2): ref[f"E{i}"] = v
    ch = wb.create_sheet("Changelog")
    for j, h in enumerate(["date", "version", "who", "indicator_id(s)", "what changed", "why"], start=1):
        c = ch.cell(row=1, column=j, value=h); c.font = HDR_FONT; c.fill = HDR_FILL
    ch.append([dt.date.today().isoformat(), version, "Dendri", "all", "Taxonomy replaced by Datapoints Methodology v2 (green jobs / worker attributes)",
               "Pilot on the five banks; v0.x ESG indicator set retired"])
    wb.save(out)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("src"); ap.add_argument("--version", required=True)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "taxonomy", "SANARA_Indicator_Taxonomy.xlsx"))
    a = ap.parse_args()
    rows = convert(a.src)
    write(rows, a.out, a.version, os.path.basename(a.src))
    print(f"{len(rows)} datapoints -> {a.out}")
    for r in rows[:3]: print(" ", r["indicator_id"], r["value_type"], r["unit_allowed"], "| ID:", r["keywords_id"][:50], "| EN:", r["keywords_en"][:50])


if __name__ == "__main__":
    main()
