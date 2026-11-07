"""Export extractions to a QC workbook in the Datapoints Methodology layout (the pilot collection sheet).

One row per datapoint candidate (one pass-1/pass-2 pair). The AI pre-fills the collector columns; the reviewer
checks them against the page and fills Review Status. Layout and colours follow the methodology workbook:
  Blue    = datapoint details and document facts, don't edit
  Yellow  = filled by the AI, the reviewer may change it (any change to Result / Page / Excerpt = Corrected)
  Red Result cell = wrong format for the row's Result Type
  Grey    = AI check columns (second pass, gates, consistency) to help the review

  export DATABASE_URL=... [SUPABASE_URL=... SUPABASE_SECRET_KEY=...]
  python3 -I pipeline/qc_export.py --run run_xxx [--ticker ADRO] [--include-decided] [--out qc/]
  (--run selects the run's DOCUMENTS: every pending row for them is exported, whichever run produced it)
  python3 -I pipeline/qc_export.py --pending
"""
import argparse, os, sys, datetime as dt
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import FormulaRule
from openpyxl.utils import get_column_letter
sys.path.insert(0, os.path.dirname(__file__))
from common import db, recording_scale  # noqa: E402

FONT = "Arial"
HDR = (Font(name=FONT, bold=True, color="FFFFFF", size=10), PatternFill("solid", fgColor="141311"))
BLUE = (Font(name=FONT, color="1F3A93", size=10), PatternFill("solid", fgColor="DDE7F5"))
YELLOW = (Font(name=FONT, color="0000FF", size=10), PatternFill("solid", fgColor="FFFF00"))
GREY = (Font(name=FONT, color="444444", size=9), PatternFill("solid", fgColor="EFEFEF"))

STATUS_LABEL = {
    "disclosed_quantitative": "Disclosed – quantitative", "disclosed_qualitative": "Disclosed – qualitative",
    "partially_disclosed": "Partially disclosed", "not_disclosed": "Not disclosed", "not_applicable": "Not applicable",
}
REVIEW_LABEL = {"approved": "Approved", "corrected": "Corrected", "rejected": "Rejected", "deferred": "Deferred"}
SOURCE_TYPE = {"sustainability_report": "Sustainability report", "annual_report": "Annual report",
               "idx_financials": "IDX filing", "web_snapshot": "Official website", "other": "Other"}
RESULT_TYPE = {"numeric": "Number", "boolean": "Y/N", "categorical": "Category", "text": "Text"}

# (header, width, kind)  kind: B blue/locked, Y yellow/AI-filled editable, I yellow/reviewer input, G grey/AI check
COLS = [
    ("COMPANY TICKER", 9, "B"), ("COMPANY NAME", 24, "B"), ("Reporting Year", 8, "B"),
    ("Datapoint ID", 18, "B"), ("Datapoint", 30, "B"), ("Result Type", 9, "B"), ("Unit", 14, "B"),
    ("Result", 16, "Y"), ("Disclosure Status", 20, "Y"), ("Green-specific? (Y/N)", 9, "Y"),
    ("Source Type", 14, "B"), ("Document Title", 26, "B"), ("Source URL", 18, "B"),
    ("Page No.", 8, "Y"), ("Excerpt / Quote", 60, "Y"), ("Language", 8, "B"),
    ("Standard Ref. Found in Report", 18, "Y"), ("Confidence", 10, "Y"),
    ("Collected By", 20, "B"), ("Date Collected (YYYY-MM-DD)", 12, "B"),
    ("Reviewed By", 14, "I"), ("Review Status", 12, "I"), ("Reason Code", 20, "I"), ("Notes", 40, "I"),
    ("AI check", 14, "G"), ("Second pass", 22, "G"), ("Supporting pages", 34, "G"), ("Consistency", 28, "G"),
    ("Boundary note", 30, "G"), ("Why this page", 30, "G"), ("Open PDF", 9, "G"), ("pair_id", 10, "G"),
]
SOURCE_KIND_TYPE = {"gap": "— not found in report", "rule": "Document record", "manual": "External source"}


def signed_url(storage_path, page):
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_SECRET_KEY")
    if not (url and key and storage_path): return None
    try:
        from supabase import create_client
        r = create_client(url, key).storage.from_("source-docs").create_signed_url(storage_path, 7 * 24 * 3600)
        u = r.get("signedURL") or r.get("signedUrl")
        return f"{u}#page={page}" if u else None
    except Exception:
        return None


def fetch_pairs(cur, run_id=None, ticker=None, include_decided=False, all_candidates=False):
    where, args = ([] if include_decided else ["e.qc_status = 'pending'"]), []
    if not all_candidates: where.append("coalesce(e.qc_primary, true)")
    if run_id: where.append("e.doc_id in (select unnest(doc_ids) from extraction_runs where run_id = %s)"); args.append(run_id)
    if ticker: where.append("e.ticker = %s"); args.append(ticker)
    cur.execute(f"""
      select e.pair_id::text, e.pass_no, e.ticker, s.name, e.period_fy, e.indicator_id, i.label, i.value_type, i.unit_default,
             e.disclosed, e.value_num, e.value_text, e.value_bool, e.value_normalised, e.unit_normalised, e.unit_as_printed,
             e.page, e.quote, e.model_confidence, e.agreement, e.gate_quote, e.gate_period, e.gate_unit, e.boundary_note,
             d.doc_type, d.title, d.source_url, d.language, d.storage_path, d.doc_id, r.run_id, r.started_at,
             e.qc_status, e.qc_by, e.qc_reason_code, e.qc_note, e.qc_disclosure_status, e.qc_green_specific,
             e.qc_confidence_label, e.qc_standard_ref, e.source_kind, e.qc_rank_reason, i.unit_default as rec_unit,
             dp.source_url as page_url, dp.retrieved_at as page_retrieved
      from extractions e join indicators i using (indicator_id) join documents d using (doc_id)
           left join document_pages dp on dp.doc_id = e.doc_id and dp.page = e.page
           join issuers s on s.ticker = e.ticker join extraction_runs r using (run_id)
      where {' and '.join(where) or 'true'}
      order by e.ticker, e.period_fy, e.indicator_id, e.page, e.pass_no""", args)
    cols = [c.name for c in cur.description]
    pairs = {}
    for row in cur.fetchall():
        r = dict(zip(cols, row))
        p = pairs.setdefault(r["pair_id"], {"passes": {}})
        p["passes"][r["pass_no"]] = r
    out = []
    for pid, p in pairs.items():
        p1 = p["passes"].get(1) or next(iter(p["passes"].values()))
        p2 = p["passes"].get(2)
        if not p1["disclosed"] and p2 and p2["disclosed"]:     # auditor pass found it, analyst pass did not: show the auditor's values
            p1, p2 = p2, p1
        gates = [x.get(g) for x in p["passes"].values() for g in ("gate_quote", "gate_period", "gate_unit")]
        out.append({"pair_id": pid, "p1": p1, "p2": p2, "gate_fail": any(g is False for g in gates)})
    return out


def result_of(r):
    """Result in the datapoint's RECORDING unit (IDR million -> millions), as the methodology asks."""
    vt = r["value_type"]
    if vt == "boolean": return None if r["value_bool"] is None else ("Y" if r["value_bool"] else "N")
    if vt == "numeric":
        v = r["value_normalised"] if r["value_normalised"] is not None else r["value_num"]
        if v is None: return None
        v = float(v) / recording_scale(r.get("rec_unit") or "")
        return round(v, 6)
    return r["value_text"]


def supporting(cur, r):
    """Other candidate pages for the same datapoint/year in this run: 'p.12=80123 (agree) · p.40=80100 (QUOTE?)'."""
    cur.execute("""select e.page, e.value_normalised, e.value_text, e.value_bool, e.agreement, e.gate_quote, e.qc_rank, i.value_type
                   from extractions e join indicators i using (indicator_id)
                   where e.doc_id=%s and e.ticker=%s and e.indicator_id=%s and e.period_fy=%s and e.pass_no=1 and e.disclosed
                     and e.source_kind='page' and e.qc_status='pending' and coalesce(e.qc_primary,false)=false order by e.qc_rank nulls last, e.page""",
                (r["doc_id"], r["ticker"], r["indicator_id"], r["period_fy"]))
    out = []
    for page, vn, vt_, vb, agr, gq, rank, vtype in cur.fetchall():
        if vtype == "numeric": v = f"{float(vn) / recording_scale(r.get('rec_unit') or ''):g}" if vn is not None else "?"
        elif vtype == "boolean": v = "Y" if vb else "N"
        else: v = (vt_ or "")[:30]
        flags = ("agree" if agr == "agree" else "disagree") + ("" if gq else ", QUOTE?")
        out.append(f"p.{page}={v} ({flags})")
    return " · ".join(out)


def confidence_of(p):
    """Methodology scale. High = clearly stated and both passes agree with all gates passing.
    Medium = agree but model unsure, or passes disagree. Low = a mechanical gate failed."""
    r = p["p1"]
    if r.get("qc_confidence_label"): return r["qc_confidence_label"]
    if p["gate_fail"]: return "Low"
    if r["agreement"] == "disagree": return "Medium"
    return "High" if (r["model_confidence"] or 0) >= 0.8 else "Medium"


def ai_check(p):
    if p["gate_fail"]: return "GATE FAIL"
    if p["p1"]["pass_no"] == 2: return "AUDITOR ONLY"
    return {"agree": "agree", "disagree": "DISAGREE", "single": "single pass"}.get(p["p1"]["agreement"], "")


def consistency(pairs):
    groups = {}
    for p in pairs: groups.setdefault((p["p1"]["ticker"], p["p1"]["indicator_id"], p["p1"]["period_fy"]), []).append(p)
    for g in groups.values():
        if len(g) < 2: continue
        vals = {p["pair_id"]: result_of(p["p1"]) for p in g}
        distinct = {v for v in vals.values() if v is not None}
        for p in g:
            others = [o for o in g if o is not p]
            p["consistency"] = ("CONFLICT vs " + "; ".join(f"p.{o['p1']['page']}={vals[o['pair_id']]}" for o in others)
                                if len(distinct) > 1 else "same value also on " + ", ".join(f"p.{o['p1']['page']}" for o in others))
    return pairs


def write_workbook(pairs, codes, cur=None, all_pairs=None):
    pairs = consistency(pairs)
    wb = Workbook(); ws = wb.active; ws.title = "QC"
    col = {h: get_column_letter(j) for j, (h, _, _) in enumerate(COLS, start=1)}
    for j, (h, w, kind) in enumerate(COLS, start=1):
        c = ws.cell(row=1, column=j, value=h); c.font, c.fill = HDR
        c.alignment = Alignment(wrap_text=True, vertical="center"); ws.column_dimensions[get_column_letter(j)].width = w
    ws.row_dimensions[1].height = 42
    ws.freeze_panes = "H2"
    for i, p in enumerate(pairs, start=2):
        r, r2 = p["p1"], p["p2"]
        unit = r["unit_normalised"] or r["unit_default"] or ""
        kind = r.get("source_kind") or "page"
        status = r["qc_disclosure_status"] or ("not_disclosed" if kind in ("gap", "manual") else
                                               "disclosed_quantitative" if r["value_type"] in ("numeric", "boolean") else "disclosed_qualitative")
        second = ""
        if r2:
            v2 = result_of(r2)
            second = (format(v2, "f").rstrip("0").rstrip(".") if isinstance(v2, float) else None) if isinstance(v2, float) else None
            second = second if second is not None else str(v2 if v2 is not None else "—")
            if r2["page"] != r["page"]: second += f" (p.{r2['page']})"
        vals = {
            "COMPANY TICKER": r["ticker"], "COMPANY NAME": r["name"], "Reporting Year": r["period_fy"],
            "Datapoint ID": r["indicator_id"], "Datapoint": r["label"], "Result Type": RESULT_TYPE.get(r["value_type"], "Text"),
            "Unit": (r.get("rec_unit") or unit) if r["value_type"] == "numeric" else RESULT_TYPE.get(r["value_type"]),
            "Result": result_of(r) if kind != "gap" else None, "Disclosure Status": STATUS_LABEL[status],
            "Green-specific? (Y/N)": "Y" if r["qc_green_specific"] else "N",
            "Source Type": SOURCE_KIND_TYPE.get(kind) or SOURCE_TYPE.get(r["doc_type"], r["doc_type"]), "Document Title": r["title"] or r["doc_id"],
            "Source URL": r.get("page_url") or r["source_url"], "Page No.": r["page"] or None, "Excerpt / Quote": r["quote"] or None,
            "Language": {"id": "ID", "en": "EN"}.get(r["language"], r["language"]),
            "Standard Ref. Found in Report": r["qc_standard_ref"], "Confidence": confidence_of(p) if kind == "page" else ("High" if kind == "rule" else None),
            "Collected By": f"SANARA AI · {r['run_id']}", "Date Collected (YYYY-MM-DD)": f"{r['started_at']:%Y-%m-%d}",
            "Reviewed By": r["qc_by"], "Review Status": REVIEW_LABEL.get(r["qc_status"]),
            "Reason Code": r["qc_reason_code"], "Notes": r["qc_note"],
            "AI check": ai_check(p) if kind == "page" else kind.upper(), "Second pass": second,
            "Supporting pages": supporting(cur, r) if (cur is not None and kind == "page") else "",
            "Consistency": p.get("consistency"), "Boundary note": r["boundary_note"], "Why this page": r.get("qc_rank_reason"),
            "Open PDF": "open" if r["page"] else "", "pair_id": p["pair_id"][:8],
        }
        for j, (h, _, kind) in enumerate(COLS, start=1):
            c = ws.cell(row=i, column=j, value=vals.get(h))
            c.font, c.fill = {"B": BLUE, "Y": YELLOW, "I": YELLOW, "G": GREY}[kind]
            c.alignment = Alignment(wrap_text=True, vertical="top")
        u = r.get("page_url") or (signed_url(r["storage_path"], r["page"]) if r["page"] else None)
        pdf = ws[f"{col['Open PDF']}{i}"]
        if u: pdf.hyperlink = u; pdf.font = Font(name=FONT, color="7A2E1F", underline="single", size=9)
        elif r["page"]: pdf.value = f"p.{r['page']}"
        if r.get("page_url") or r["source_url"]:
            ws[f"{col['Source URL']}{i}"].hyperlink = r.get("page_url") or r["source_url"]
        ws.row_dimensions[i].height = 72
    n = max(len(pairs) + 1, 2)

    def dv(formula, letter):
        d = DataValidation(type="list", formula1=formula, allow_blank=True); ws.add_data_validation(d); d.add(f"{letter}2:{letter}{n}")
    dv('"Disclosed – quantitative,Disclosed – qualitative,Partially disclosed,Not disclosed,Not applicable"', col["Disclosure Status"])
    dv('"Y,N"', col["Green-specific? (Y/N)"])
    dv('"High,Medium,Low"', col["Confidence"])
    dv('"Approved,Corrected,Rejected,Deferred"', col["Review Status"])
    dv(f"=Reference!$A$2:$A${len(codes) + 1}", col["Reason Code"])

    res, rt = col["Result"], col["Result Type"]
    ws.conditional_formatting.add(f"{res}2:{res}{n}", FormulaRule(
        formula=[f'AND({res}2<>"",OR(AND(${rt}2="Number",NOT(ISNUMBER({res}2))),AND(${rt}2="Y/N",{res}2<>"Y",{res}2<>"N")))'],
        fill=PatternFill("solid", fgColor="F4CCCC"), font=Font(name=FONT, color="9C0006", bold=True)))
    ai, cs = col["AI check"], col["Consistency"]
    ws.conditional_formatting.add(f"{ai}2:{ai}{n}", FormulaRule(formula=[f'{ai}2="GATE FAIL"'], fill=PatternFill("solid", fgColor="F4CCCC")))
    ws.conditional_formatting.add(f"{ai}2:{ai}{n}", FormulaRule(formula=[f'{ai}2="DISAGREE"'], fill=PatternFill("solid", fgColor="FFE5B4")))
    ws.conditional_formatting.add(f"{ai}2:{ai}{n}", FormulaRule(formula=[f'{ai}2="agree"'], fill=PatternFill("solid", fgColor="D9EAD3")))
    ws.conditional_formatting.add(f"{cs}2:{cs}{n}", FormulaRule(formula=[f'LEFT({cs}2,8)="CONFLICT"'], fill=PatternFill("solid", fgColor="FFE5B4")))
    rs = col["Review Status"]
    ws.conditional_formatting.add(f"{rs}2:{rs}{n}", FormulaRule(formula=[f'{rs}2="Rejected"'], fill=PatternFill("solid", fgColor="F4CCCC")))
    ws.conditional_formatting.add(f"{rs}2:{rs}{n}", FormulaRule(formula=[f'OR({rs}2="Approved",{rs}2="Corrected")'], fill=PatternFill("solid", fgColor="D9EAD3")))
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLS))}{n}"

    ref = wb.create_sheet("Reference")
    for j, h in enumerate(["reason_code", "label", "feeds_back_to"], start=1):
        c = ref.cell(row=1, column=j, value=h); c.font, c.fill = HDR
    for i, (code, label, fb) in enumerate(codes, start=2):
        ref[f"A{i}"], ref[f"B{i}"], ref[f"C{i}"] = code, label, fb
    ref.column_dimensions["A"].width = 24; ref.column_dimensions["B"].width = 56; ref.column_dimensions["C"].width = 30

    if all_pairs:
        ac = wb.create_sheet("All candidates")
        hdr = ["Datapoint ID", "Datapoint", "Page", "Rank", "Result", "Unit", "Second pass", "AI check", "Excerpt", "Why ranked here", "pair_id"]
        for j, h in enumerate(hdr, start=1):
            c = ac.cell(row=1, column=j, value=h); c.font, c.fill = HDR
        for w, L in zip([12, 30, 6, 6, 14, 12, 14, 12, 60, 40, 10], "ABCDEFGHIJK"): ac.column_dimensions[L].width = w
        rows = sorted((q for q in all_pairs if q["p1"].get("source_kind", "page") == "page" and q["p1"]["disclosed"]),
                      key=lambda q: (q["p1"]["indicator_id"], q["p1"].get("qc_rank") or 99, q["p1"]["page"]))
        for i, q in enumerate(rows, start=2):
            r = q["p1"]; v2 = result_of(q["p2"]) if q["p2"] else None
            for j, v in enumerate([r["indicator_id"], r["label"], r["page"], r.get("qc_rank"), result_of(r), r.get("rec_unit") or r["unit_normalised"],
                                   v2, ai_check(q), r["quote"], r.get("qc_rank_reason"), q["pair_id"][:8]], start=1):
                c = ac.cell(row=i, column=j, value=v); c.font = GREY[0]; c.alignment = Alignment(wrap_text=True, vertical="top")
            if r.get("qc_rank") == 1:
                for j in range(1, len(hdr) + 1): ac.cell(row=i, column=j).fill = PatternFill("solid", fgColor="D9EAD3")
        ac.freeze_panes = "C2"

    rd = wb.create_sheet("READ ME")
    lines = [
        ("QC workbook – Datapoints Methodology layout", True), ("", False),
        ("One row per datapoint. The AI read the whole report, kept the best page for each datapoint, and filled the collector columns the way a human collector would. Your job is to check each row against the page.", False),
        ("Click 'open' in Open PDF to see the page. Compare Result and Excerpt with the page, the year column, and the Unit. Result is in the Unit shown (IDR million means millions).", False),
        ("Supporting pages lists the other pages where the AI found the same datapoint, with their values. The 'All candidates' sheet has every candidate with its rank. If a supporting page is the better source, change Page No. / Result / Excerpt and mark Corrected.", False),
        ("Rows with Source Type '— not found in report' are gaps: the AI found nothing. Approve to confirm 'Not disclosed', or enter Page No., Result and Excerpt and mark Corrected.", False),
        ("Rows with Source Type 'Official website' come from the issuer's own website (Tier 2), crawled only for datapoints the report did not disclose. Source URL opens the page as it is now; the text the AI read is stored in the snapshot with its retrieval date.", False),
        ("Rows with 'Document record' are derived from the documents on file (G01, G02). Rows with 'External source' (E03, E04) are for you to fill from IDX / rating providers; put the URL in Notes.", False),
        ("", False), ("COLUMN COLOURS", True),
        ("Blue – datapoint and document details. Don't edit.", False),
        ("Yellow – filled by the AI, you may change it. Reviewed By / Review Status / Reason Code / Notes are yours to fill.", False),
        ("Grey – AI check: second pass value, mechanical gates, other pages with the same datapoint. Use it to decide, don't edit.", False),
        ("Red Result cell – wrong format for the row's Result Type (text in a Number row, anything but Y/N in a Y/N row). Fix before submitting.", False),
        ("", False), ("REVIEW STATUS", True),
        ("Approved – Result, Page No. and Excerpt are right as shown. You may still change Disclosure Status, Green-specific, Confidence and Standard Ref.", False),
        ("Corrected – right datapoint, but you changed Result, Page No. or Excerpt. Reason Code required. Result is entered in the Unit shown (numbers only, no %, no separators).", False),
        ("Rejected – not a valid disclosure. Reason Code required (not_disclosed, duplicate, wrong_indicator, …).", False),
        ("Deferred – ask the other reviewer. Nothing is imported for this row.", False),
        ("Rows left blank are not imported and stay pending.", False),
        ("", False), ("RULES", True),
        ("Reported figures first. A zero is only approved when the report says zero; silence is not zero.", False),
        ("Disclosure Status: Disclosed – quantitative / qualitative / Partially disclosed for rows with a value. Not disclosed or Not applicable only on gap or external-source rows (Approve = the gap is confirmed as a finding).", False),
        ("AI check GATE FAIL means the quote was not found verbatim on the page, or the year or unit failed the check. Never approve it without reading the page yourself.", False),
        ("Consistency CONFLICT means the same datapoint has a different value on another page. Approve the authoritative one (tables beat narrative), Reject the other with duplicate.", False),
        ("", False), ("Save the file with the same name and upload it to qc_reviewed/ in GitHub. It is imported automatically.", False),
    ]
    for i, (t, bold) in enumerate(lines, start=1):
        c = rd.cell(row=i, column=1, value=t); c.font = Font(name=FONT, bold=bold, size=12 if i == 1 else 10)
        c.alignment = Alignment(wrap_text=True, vertical="top")
    rd.column_dimensions["A"].width = 120
    wb.move_sheet("READ ME", offset=-2)
    wb.active = wb.sheetnames.index("QC")
    return wb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run"); ap.add_argument("--ticker"); ap.add_argument("--pending", action="store_true")
    ap.add_argument("--include-decided", action="store_true", help="also export rows already reviewed (prefilled with the decision)")
    ap.add_argument("--reviewer", default=""); ap.add_argument("--out", default="qc")
    a = ap.parse_args()
    if not (a.run or a.pending or a.ticker): sys.exit("give --run run_id, --ticker or --pending")
    os.makedirs(a.out, exist_ok=True)
    with db() as conn, conn.cursor() as cur:
        cur.execute("select code, label, feeds_back_to from qc_reason_codes order by code"); codes = cur.fetchall()
        pairs = fetch_pairs(cur, a.run, a.ticker, a.include_decided)
        if not pairs: print("no pending rows to export for this selection"); return
        everything = fetch_pairs(cur, a.run, a.ticker, a.include_decided, all_candidates=True)
        cur.execute("select indicator_id, sort_order from indicators"); order = dict(cur.fetchall())
        pairs.sort(key=lambda p: (order.get(p["p1"]["indicator_id"], 9999), p["p1"]["page"]))
        by_ticker, all_by_ticker = {}, {}
        for p in pairs: by_ticker.setdefault(p["p1"]["ticker"], []).append(p)
        for p in everything: all_by_ticker.setdefault(p["p1"]["ticker"], []).append(p)
        tag = a.run or ("all" if a.include_decided else "pending")
        for t, ps in by_ticker.items():
            path = os.path.join(a.out, f"QC_{t}_{tag}_{dt.date.today():%Y%m%d}.xlsx")
            wb = write_workbook(ps, codes, cur, all_by_ticker.get(t))
            if a.reviewer:
                c = next(j for j, (h, _, _) in enumerate(COLS, start=1) if h == "Reviewed By")
                for i in range(2, len(ps) + 2):
                    if not wb["QC"].cell(row=i, column=c).value: wb["QC"].cell(row=i, column=c, value=a.reviewer)
            wb.save(path)
            agree = sum(1 for p in ps if p["p1"]["agreement"] == "agree")
            print(f"{path}: {len(ps)} rows ({agree} agree, {len(ps) - agree} other)")


if __name__ == "__main__":
    main()
