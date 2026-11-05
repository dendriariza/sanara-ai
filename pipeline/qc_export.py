"""Export pending extractions to a QC workbook the sustainability team reviews in Excel.

One row per PAIR (pass 1 and pass 2 side by side). Columns the reviewer fills are blue-on-yellow with dropdowns.
Conditional formatting: disagreement = amber, failed gate = red, agree+all gates = green.
The `source` column is a hyperlink to the PDF page (signed Storage URL, valid 7 days) when SUPABASE_URL/SECRET_KEY are set.

  export DATABASE_URL=... [SUPABASE_URL=... SUPABASE_SECRET_KEY=...]
  python3 -I pipeline/qc_export.py --run run_xxx [--ticker ADRO] [--reviewer "Name"] [--out qc/]
  python3 -I pipeline/qc_export.py --pending            # everything pending, split one file per ticker
"""
import argparse, os, sys, datetime as dt
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import FormulaRule
from openpyxl.utils import get_column_letter
sys.path.insert(0, os.path.dirname(__file__))
from common import db  # noqa: E402

FONT = "Arial"
HDR = (Font(name=FONT, bold=True, color="FFFFFF", size=10), PatternFill("solid", fgColor="141311"))
INPUT = (Font(name=FONT, color="0000FF", size=10), PatternFill("solid", fgColor="FFFF00"))
BODY = Font(name=FONT, size=10)

COLS = [
 ("pair_id", 10), ("ticker", 8), ("doc_id", 24), ("fy", 6), ("indicator_id", 20), ("indicator", 30), ("page", 6), ("source", 10),
 ("p1_disclosed", 9), ("p1_value", 16), ("p1_unit", 14), ("p1_mult", 12), ("p1_period", 10), ("p1_quote", 60), ("p1_conf", 7),
 ("p2_disclosed", 9), ("p2_value", 16), ("p2_unit", 14), ("p2_mult", 12), ("p2_period", 10), ("p2_quote", 60), ("p2_conf", 7),
 ("agreement", 10), ("gate_quote", 9), ("gate_period", 9), ("gate_unit", 9), ("value_normalised", 16), ("consistency", 30), ("boundary_note", 36),
 ("DECISION", 12), ("corrected_value", 16), ("corrected_unit", 14), ("corrected_page", 10), ("REASON_CODE", 20), ("note", 40), ("reviewer", 14),
]
INPUT_COLS = {"DECISION", "corrected_value", "corrected_unit", "corrected_page", "REASON_CODE", "note", "reviewer"}


def signed_url(storage_path, page):
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_SECRET_KEY")
    if not (url and key and storage_path): return None
    try:
        from supabase import create_client
        sb = create_client(url, key)
        r = sb.storage.from_("source-docs").create_signed_url(storage_path, 7 * 24 * 3600)
        u = r.get("signedURL") or r.get("signedUrl")
        return f"{u}#page={page}" if u else None
    except Exception:
        return None


def fetch_pairs(cur, run_id=None, ticker=None, pending_only=True):
    where = ["e.qc_status = 'pending'"] if pending_only else ["true"]
    args = []
    if run_id: where.append("e.run_id = %s"); args.append(run_id)
    if ticker: where.append("e.ticker = %s"); args.append(ticker)
    cur.execute(f"""
      select e.pair_id, e.ticker, e.doc_id, e.period_fy, e.indicator_id, i.label, e.page, d.storage_path,
             e.pass_no, e.disclosed, coalesce(e.value_num::text, e.value_text, e.value_bool::text), e.unit_as_printed,
             e.multiplier_as_printed, e.period_as_printed, e.quote, e.model_confidence, e.agreement, e.gate_quote, e.gate_period,
             e.gate_unit, e.value_normalised, e.boundary_note, e.extraction_id
      from extractions e join indicators i using (indicator_id) join documents d using (doc_id)
      where {' and '.join(where)} order by e.ticker, e.doc_id, e.indicator_id, e.page, e.pass_no""", args)
    pairs = {}
    for r in cur.fetchall():
        p = pairs.setdefault(str(r[0]), {"pair_id": str(r[0]), "ticker": r[1], "doc_id": r[2], "fy": r[3], "indicator_id": r[4],
                                         "indicator": r[5], "page": r[6], "storage_path": r[7], "agreement": r[16],
                                         "gate_quote": r[17], "gate_period": r[18], "gate_unit": r[19], "value_normalised": r[20],
                                         "boundary_note": r[21]})
        k = f"p{r[8]}"
        p[k] = {"disclosed": r[9], "value": r[10], "unit": r[11], "mult": r[12], "period": r[13], "quote": r[14], "conf": r[15]}
        # gates: take the stricter (both passes must pass to show ✓)
        for g, idx in (("gate_quote", 17), ("gate_period", 18), ("gate_unit", 19)):
            if r[idx] is False: p[g] = False
    return list(pairs.values())


def consistency_flags(pairs):
    """Same ticker/indicator/FY extracted from different pages with different values -> flag every member.
    This is the methodology's internal-consistency layer surfacing at QC time; table vs narrative is the usual cause."""
    groups = {}
    for p in pairs:
        groups.setdefault((p["ticker"], p["indicator_id"], p["fy"]), []).append(p)
    for g in groups.values():
        if len(g) < 2: continue
        vals = {}
        for p in g:
            v = p.get("value_normalised")
            if v is None: v = (p.get("p1") or {}).get("value")
            vals[p["pair_id"]] = v
        distinct = {round(float(v), 6) if isinstance(v, (int, float)) or (isinstance(v, str) and v.replace('.', '', 1).isdigit()) else v
                    for v in vals.values() if v is not None}
        for p in g:
            others = [f"p.{o['page']}={vals[o['pair_id']]}" for o in g if o is not p]
            if len(distinct) > 1:
                p["consistency"] = "CONFLICT vs " + "; ".join(others)
            else:
                p["consistency"] = "same value also on " + ", ".join(f"p.{o['page']}" for o in g if o is not p)
    return pairs


def write_workbook(pairs, path, reviewer=""):
    pairs = consistency_flags(pairs)
    wb = Workbook(); ws = wb.active; ws.title = "QC"
    for j, (h, w) in enumerate(COLS, start=1):
        c = ws.cell(row=1, column=j, value=h); c.font, c.fill = HDR; ws.column_dimensions[get_column_letter(j)].width = w
        c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.freeze_panes = "I2"
    tick = lambda v: "✓" if v is True else ("✗" if v is False else "")
    for i, p in enumerate(pairs, start=2):
        p1, p2 = p.get("p1", {}), p.get("p2", {})
        vals = {
            "pair_id": p["pair_id"][:8], "ticker": p["ticker"], "doc_id": p["doc_id"], "fy": p["fy"], "indicator_id": p["indicator_id"],
            "indicator": p["indicator"], "page": p["page"], "source": "open PDF",
            "p1_disclosed": tick(p1.get("disclosed")), "p1_value": p1.get("value"), "p1_unit": p1.get("unit"), "p1_mult": p1.get("mult"),
            "p1_period": p1.get("period"), "p1_quote": p1.get("quote"), "p1_conf": p1.get("conf"),
            "p2_disclosed": tick(p2.get("disclosed")), "p2_value": p2.get("value"), "p2_unit": p2.get("unit"), "p2_mult": p2.get("mult"),
            "p2_period": p2.get("period"), "p2_quote": p2.get("quote"), "p2_conf": p2.get("conf"),
            "agreement": p.get("agreement"), "gate_quote": tick(p.get("gate_quote")), "gate_period": tick(p.get("gate_period")),
            "gate_unit": tick(p.get("gate_unit")), "value_normalised": float(p["value_normalised"]) if p.get("value_normalised") is not None else None,
            "consistency": p.get("consistency"), "boundary_note": p.get("boundary_note"), "reviewer": reviewer,
        }
        for j, (h, _) in enumerate(COLS, start=1):
            c = ws.cell(row=i, column=j, value=vals.get(h))
            c.font = BODY; c.alignment = Alignment(wrap_text=True, vertical="top")
            if h in INPUT_COLS: c.font, c.fill = INPUT
            if h == "source":
                u = signed_url(p.get("storage_path"), p["page"])
                if u: c.hyperlink = u; c.font = Font(name=FONT, color="7A2E1F", underline="single", size=10)
                else: c.value = f"p.{p['page']}"
        ws.row_dimensions[i].height = 75
    n = len(pairs) + 1
    col = {h: get_column_letter(j) for j, (h, _) in enumerate(COLS, start=1)}
    # dropdowns
    dv1 = DataValidation(type="list", formula1='"approve,correct,reject,defer"', allow_blank=True); ws.add_data_validation(dv1); dv1.add(f"{col['DECISION']}2:{col['DECISION']}{n}")
    dv2 = DataValidation(type="list", formula1="=Reference!$A$2:$A$9", allow_blank=True); ws.add_data_validation(dv2); dv2.add(f"{col['REASON_CODE']}2:{col['REASON_CODE']}{n}")
    # row colouring by status
    rng = f"A2:{get_column_letter(len(COLS))}{n}"
    a, gq, gp, gu, dec = col["agreement"], col["gate_quote"], col["gate_period"], col["gate_unit"], col["DECISION"]
    ws.conditional_formatting.add(rng, FormulaRule(formula=[f'${dec}2<>""'], fill=PatternFill("solid", fgColor="E8E6E1")))
    ws.conditional_formatting.add(rng, FormulaRule(formula=[f'OR(${gq}2="✗",${gp}2="✗",${gu}2="✗")'], fill=PatternFill("solid", fgColor="F4CCCC")))
    ws.conditional_formatting.add(rng, FormulaRule(formula=[f'${a}2="disagree"'], fill=PatternFill("solid", fgColor="FFE5B4")))
    cc = col["consistency"]
    ws.conditional_formatting.add(rng, FormulaRule(formula=[f'LEFT(${cc}2,8)="CONFLICT"'], fill=PatternFill("solid", fgColor="FFE5B4")))
    ws.conditional_formatting.add(rng, FormulaRule(formula=[f'AND(${a}2="agree",${gq}2="✓",${gp}2="✓",OR(${gu}2="✓",${gu}2=""))'], fill=PatternFill("solid", fgColor="D9EAD3")))
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLS))}{n}"
    # reference + instructions
    rs = wb.create_sheet("Reference")
    for j, h in enumerate(["reason_code", "label", "feeds_back_to"], start=1):
        c = rs.cell(row=1, column=j, value=h); c.font, c.fill = HDR
    rs.column_dimensions["A"].width = 24; rs.column_dimensions["B"].width = 56; rs.column_dimensions["C"].width = 30
    rd = wb.create_sheet("README")
    lines = [
     "QC workbook — how to review", "",
     "Each row is one candidate value: two independent model passes (p1 analyst, p2 skeptical auditor) on the same page.",
     "Green = passes agree and all mechanical gates pass. Amber = passes disagree, or the same indicator/year has a different value on another page (consistency column). Red = a gate failed (quote not found verbatim on page, wrong period, unit not allowed).",
     "Consistency CONFLICT: decide which figure is authoritative (performance tables usually beat narrative text), approve that row, reject the other with REASON_CODE=duplicate and say why in note. The conflict itself is kept for the internal-consistency assessment.",
     "Click 'open PDF' in the source column to see the page. Compare the quote with the page, check the year column and the unit/multiplier.",
     "", "Fill the blue/yellow columns:",
     "DECISION  approve = p1 value is right as shown · correct = right indicator/page but value/unit/page needs fixing (fill corrected_*) · reject = not a valid disclosure (fill REASON_CODE) · defer = ask the other reviewer",
     "corrected_value  as printed in the report (e.g. 1.234.567 or 12,5). corrected_unit as printed. corrected_page only if the value is actually on another page.",
     "REASON_CODE  required for reject and correct. note is free text — write what the model got wrong; it feeds the taxonomy's extraction_notes.",
     "reviewer  your name. Save the file with the same name and give it back for import (pipeline/qc_import.py).",
     "", "Rules: never approve a row whose gate_quote is ✗ without checking the page yourself. A 'zero' is only approved when the report says zero. Silence is not zero.",
    ]
    for i, t in enumerate(lines, start=1):
        c = rd.cell(row=i, column=1, value=t); c.font = Font(name=FONT, bold=(i == 1 or t.endswith(":")), size=11 if i == 1 else 10)
        c.alignment = Alignment(wrap_text=True, vertical="top")
    rd.column_dimensions["A"].width = 120
    return wb, rs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run"); ap.add_argument("--ticker"); ap.add_argument("--pending", action="store_true")
    ap.add_argument("--reviewer", default=""); ap.add_argument("--out", default="qc")
    a = ap.parse_args()
    if not (a.run or a.pending): sys.exit("give --run run_id or --pending")
    os.makedirs(a.out, exist_ok=True)
    with db() as conn, conn.cursor() as cur:
        cur.execute("select code, label, feeds_back_to from qc_reason_codes order by code"); codes = cur.fetchall()
        pairs = fetch_pairs(cur, a.run, a.ticker)
        if not pairs: sys.exit("no pending rows match")
        by_ticker = {}
        for p in pairs: by_ticker.setdefault(p["ticker"], []).append(p)
        for t, ps in by_ticker.items():
            tag = (a.run or "pending")
            path = os.path.join(a.out, f"QC_{t}_{tag}_{dt.date.today():%Y%m%d}.xlsx")
            wb, rs = write_workbook(ps, path, a.reviewer)
            for i, (code, label, fb) in enumerate(codes, start=2):
                rs[f"A{i}"] = code; rs[f"B{i}"] = label; rs[f"C{i}"] = fb
            wb.save(path)
            agree = sum(1 for p in ps if p.get("agreement") == "agree")
            print(f"{path}: {len(ps)} rows ({agree} agree, {len(ps)-agree} disagree)")


if __name__ == "__main__":
    main()
