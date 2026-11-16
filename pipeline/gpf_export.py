"""Green Project Financing: turn the definitions workbook into the two files the site reads.

  lib/gpf/public.json  definitions, stages, documents (shown on /datasets/green-project-financing/)
  lib/gpf/staff.json   pilot figures, checks, findings (shown only on /admin/datasets/green-project-financing/)

Run after the workbook changes:  python3 -I pipeline/gpf_export.py
The workbook must have been recalculated (cached formula values) before it is read.
"""
import json, re, sys
from pathlib import Path
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
BOOK = ROOT / "taxonomy/green-financing/SANARA_Green_Financing_Datapoints_v0.2.xlsx"
OUT = ROOT / "lib/gpf"

# Stage notes are written by hand: they say where the work stands, which the workbook cannot.
STAGES = [
    ("Definitions", "done", "58 datapoints drafted in eight blocks and agreed for the pilot."),
    ("Documents", "done", "Nine documents read for the pilot company: three sustainability reports, the 2025 financial statements and five bond reports. 2020 to 2025 are covered."),
    ("Extraction", "done", "Read by a pipeline built for this dataset and scored against figures read by hand. The unreviewed figures are charted in Analysis."),
    ("Review", "active", "Each figure is checked against its source page by a reviewer. Until then it is marked not reviewed wherever it appears."),
    ("Published", "todo", "Reviewed figures appear here and on the company's page."),
]
# Public wording says where the work stands, not what the company did or did not disclose: that is a finding, and findings wait for review.
PUBLIC_STATUS = {"Seen": "Located, page-checked", "Seen (web reading)": "Located, check pending", "Seen (press only)": "Located, check pending",
                 "Not yet seen": "Not located yet", "Not seen in this report": "Not located yet"}


# Definitions on the public page are company-neutral: examples taken from the pilot company's reports are removed.
NEUTRAL = [(r"\s*\([^()]*Mandiri[^()]*\)", ""), (r"\s*\(for example 166\.2 trillion, not the rounded 166\)", ""),
           (r"\s*The 2024 report used amounts raised in the year; the 2025 report uses amounts outstanding\.", "")]


def neutral(t):
    for a, b in NEUTRAL: t = re.sub(a, b, t or "")
    return t


def fmt(cell):
    v = cell.value
    if v is None or v == "": return None
    if isinstance(v, str): return v.strip()
    f = cell.number_format or ""
    if "%" in f:
        d = len(f.split(".")[1].rstrip("%")) if "." in f else 0
        return f"{v * 100:.{d}f}%"
    if "." in f.split(";")[0]:
        d = len(re.sub(r"[^0]", "", f.split(";")[0].split(".")[1]))
        return f"{v:,.{d}f}"
    if isinstance(v, float) and not v.is_integer() and "#,##0" not in f: return f"{v:g}"
    return f"{v:,.0f}"


def rows(ws, first=2, ncol=None):
    for r in ws.iter_rows(min_row=first, max_col=ncol or ws.max_column):
        yield [fmt(c) for c in r]


def main():
    wb = load_workbook(BOOK, data_only=True)
    version = re.search(r"v(\d+\.\d+)", wb["READ ME"]["A2"].value).group(1)
    updated = re.search(r"· (\d+ \w+ \d{4}) ·", wb["READ ME"]["A2"].value).group(1)

    # ---- datapoints
    blocks, staff_dp = [], {}
    for r in rows(wb["DATAPOINTS"], ncol=17):
        if not r[0] or not re.fullmatch(r"[A-Z]{2}\d{2}", r[0]): continue
        letter, name = r[1].split(". ", 1)
        name = re.sub(r" \(.*\)$", "", name)
        if not blocks or blocks[-1]["letter"] != letter: blocks.append({"letter": letter, "name": name, "datapoints": []})
        blocks[-1]["datapoints"].append({"id": r[0], "name": r[2], "definition": neutral(r[3]), "rule": neutral(r[4]), "type": r[5], "unit": r[6],
                                         "scope": r[8], "reference": r[9], "core": r[11] == "Y", "status": PUBLIC_STATUS[r[12]]})
        staff_dp[r[0]] = {"seenAt": r[13], "value": r[14], "decision": r[15], "comment": r[16]}
    counts = {}
    for b in blocks:
        for d in b["datapoints"]: counts[d["status"]] = counts.get(d["status"], 0) + 1
    total = sum(counts.values())

    # ---- instrument record
    fields, examples = [], []
    for r in rows(wb["INSTRUMENT RECORD"], ncol=7):
        if not r[0] or r[1] is None and not r[2]: continue
        if r[0].startswith("The five examples"): continue
        fields.append({"field": r[0], "how": r[1] or ""}); examples.append({"field": r[0], "values": r[2:7]})

    # ---- due diligence
    dd_pub, dd_staff, rules = [], [], []
    for r in rows(wb["DUE DILIGENCE"], ncol=6):
        if r[0] and re.fullmatch(r"DD\d\d", r[0]):
            dd_pub.append({"id": r[0], "question": r[1], "where": r[2], "record": r[3]})
            dd_staff.append({"id": r[0], "question": r[1], "why": r[4], "found": r[5]})
        elif r[0] and re.match(r"\d\. ", r[0]): rules.append(r[0][3:])

    # ---- sources
    docs, press = [], []
    for row in wb["SOURCES"].iter_rows(min_row=2, max_col=5):
        r = [fmt(c) for c in row]
        if not r[0] or r[0].startswith("All links"): continue
        how = r[3]
        if how.startswith("Press"): press.append({"title": r[0], "publisher": r[1], "url": r[2], "use": r[4]}); continue
        if how == "Web page": continue
        state = "checked" if how.startswith("Local file") else "none" if how.startswith("Not opened") else "part"
        label = {"checked": "Read, page-checked", "part": "Read, page check pending", "none": "Not read yet"}[state]
        docs.append({"title": r[0], "publisher": r[1], "url": r[2], "state": state, "label": label, "use": r[4]})

    # ---- scoping data (three tables on one sheet, each under a header row that starts with "Ref")
    tables, cur = [], None
    for r in rows(wb["SCOPING DATA"], first=1, ncol=11):
        if r[0] == "Ref": cur = {"head": [h or "" for h in r], "rows": []}; tables.append(cur); continue
        if cur is None or not r[0]: continue
        if len(r[0]) > 6: continue          # a note or a title line, not a data row
        cur["rows"].append([x or "" for x in r])

    # ---- checks
    ck = wb["CHECKS"]; checks, extra, part = [], [], 0
    for r in rows(ck, first=2, ncol=7):
        if not any(r): part += 1 if (checks and part == 0) or extra else 0; continue
        (checks if part == 0 else extra).append([x or "" for x in r])

    # ---- allocation history
    snaps, cur = [], None
    for r in rows(wb["ALLOCATION HISTORY"], ncol=10):
        if r[0]:
            key = (r[0], r[1], r[2])
            if cur is None or cur["key"] != key: cur = {"key": key, "instrument": r[0], "source": r[1], "asOf": r[2], "unit": r[6], "how": r[9], "lines": [], "sum": None, "printed": None, "note": ""}; snaps.append(cur)
            cur["lines"].append({"category": r[3], "basis": r[4], "amount": r[5], "share": r[7]})
        elif cur and r[3] == "Sum of rows": cur["sum"] = r[5]
        elif cur and r[3] == "Printed total": cur["printed"] = r[5]
        elif cur and r[3] and r[3] != "Sum minus printed total": cur["note"] = r[3]
    for s in snaps: del s["key"]

    findings = [{"no": r[0], "what": r[1], "pages": r[2], "meaning": r[3]} for r in rows(wb["FINDINGS"], ncol=4) if r[0]]
    decisions = [{"no": r[0], "decision": r[1], "outcome": r[2], "status": r[3]} for r in rows(wb["DECISIONS"], ncol=4) if r[0]]

    # ---- for the pilot pipeline: definitions with search keywords, and the hand-read figures to score a run against
    raw = load_workbook(BOOK, data_only=True)
    defs = []
    for r in raw["DATAPOINTS"].iter_rows(min_row=2, max_col=17, values_only=True):
        if not r[0] or not re.fullmatch(r"[A-Z]{2}\d{2}", str(r[0])): continue
        letter, bname = r[1].split(". ", 1)
        defs.append({"id": r[0], "block": letter, "blockName": re.sub(r" \(.*\)$", "", bname), "name": r[2], "definition": r[3], "rule": r[4], "type": r[5],
                     "unit": r[6], "allowed": r[7], "scope": r[8], "keywords": [k.strip() for k in (r[10] or "").split(";") if k.strip()]})
    ids = {d["id"] for d in defs}; key = []
    sdw = raw["SCOPING DATA"]; head = [c for c in next(sdw.iter_rows(min_row=1, max_row=1, values_only=True))]
    for r in sdw.iter_rows(min_row=2, max_col=11, values_only=True):
        if r[0] == "Ref": break                                   # the bond and press tables below are not datapoints
        if r[0] not in ids or "local file" not in str(r[10]): continue
        for col in (3, 4, 5):                                     # 2025, 2024, 2023: the columns read from the local file
            if isinstance(r[col], (int, float)):
                key.append({"id": r[0], "year": int(head[col]), "value": r[col], "unit": r[2], "page": str(r[8]), "dash": "dash" in str(r[9]).lower() and r[col] == 0})
    alloc = [{"instrument": s["instrument"], "asOf": s["asOf"], "unit": s["unit"], "printed": s["printed"],
              "lines": [{"category": l["category"], "amount": l["amount"]} for l in s["lines"]]} for s in snaps if s["how"].startswith("Local file")]
    (ROOT / "taxonomy/green-financing/definitions.json").write_text(json.dumps({"version": version, "datapoints": defs, "answerKey": key, "allocationKey": alloc}, ensure_ascii=False, indent=1) + "\n")

    # ---- document status: what the pilot pipeline has read overrides the scoping notes in the workbook
    RUN_TITLE = {"SR 2025": "Sustainability Report 2025", "SR 2024": "Sustainability Report 2024", "SR 2022": "Sustainability Report 2022", "GBR 2023": "Green Bond Report 2023",
                 "SBR 2023": "Sustainability Bond Report 2023", "SBR 2024": "Sustainability Bond Report 2024", "SBR 2025": "Sustainability Bond Report 2025",
                 "SBR 2025 REVIEW": "Sustainability Bond Report 2025, Annual Review", "FS 2025": "Audited financial statements 2025"}
    EXTRA = {"Sustainability Bond Report 2025": ("Bank Mandiri", "https://www.bankmandiri.co.id/documents/38265486/429715132/Bank+Mandiri+Sustainability+Bond+Report+2025.pdf/1fc61a04-c577-6fac-85a4-80525b5ab451?t=1742293359288", "Allocation at October 2024"),
             "Audited financial statements 2025": ("Bank Mandiri", "https://www.bankmandiri.co.id/en/web/ir/audited-financials", "Loans by sector; related-party balances")}
    run_path = ROOT / "lib/gpf/run.json"
    if run_path.exists():
        read = {RUN_TITLE.get(x["label"].upper() if "review" in x["label"].lower() else x["label"], x["label"]): x["pagesRead"] for x in json.loads(run_path.read_text()).get("BMRI", {}).get("runs", [])}
        have = {d["title"] for d in docs}
        for t, (pub, url, use) in EXTRA.items():
            if t in read and t not in have: docs.append({"title": t, "publisher": pub, "url": url, "state": "none", "label": "", "use": use})
        for d in docs:
            if d["title"] in read: d["state"], d["label"] = "part", f"Read by the pipeline, {read[d['title']]} pages"
            elif d["state"] != "none": d["state"], d["label"] = "web", "Read on the web for scoping only"
        docs.sort(key=lambda d: {"part": 0, "checked": 0, "web": 1, "none": 2}[d["state"]])

    public = {
        "version": version, "updated": updated, "pilot": {"ticker": "BMRI", "name": "Bank Mandiri"}, "window": "2020 to 2025",
        "stages": [{"name": n, "state": s, "note": t} for n, s, t in STAGES],
        "counts": {"total": total, "byStatus": counts, "core": sum(d["core"] for b in blocks for d in b["datapoints"]),
                   "docsRead": sum(d["state"] in ("part", "checked") for d in docs), "docsTotal": len(docs)},
        "blocks": blocks, "instrumentFields": fields, "externalChecks": dd_pub, "externalRules": rules, "documents": docs,
    }
    staff = {"version": version, "updated": updated, "datapoints": staff_dp, "tables": tables, "checks": checks, "checksExtra": extra,
             "allocation": snaps, "findings": findings, "decisions": decisions, "dueDiligence": dd_staff, "instrumentExamples": examples, "press": press}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "public.json").write_text(json.dumps(public, ensure_ascii=False, indent=1) + "\n")
    (OUT / "staff.json").write_text(json.dumps(staff, ensure_ascii=False, indent=1) + "\n")
    print(f"answer key: {len(key)} figures, {len(alloc)} allocation snapshots")
    print(f"v{version}: {total} datapoints in {len(blocks)} blocks; {len(docs)} documents; {len(findings)} findings; {len(snaps)} allocation snapshots; "
          f"{[len(t['rows']) for t in tables]} scoping rows; {len(checks)}+{len(extra)} check rows")


if __name__ == "__main__":
    sys.exit(main())
