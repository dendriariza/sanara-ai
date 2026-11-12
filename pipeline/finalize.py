"""Stage 5 — finalize a run's documents for QC (all pending rows for those documents, from any run): pick ONE primary candidate per (ticker, datapoint, year), add gap rows for
datapoints with no candidate, and add rule / manual rows for document-level datapoints.

Ranking (higher first), per candidate pair with pass-1 disclosed:
  +3  both passes agree               +2  quote verified on page     +1 period gate     +1 unit gate (when applicable)
  +1.5 x table_score of the page (numeric datapoints prefer performance tables over narrative)
  +1  model confidence               -2  page is a highlights/summary section (first 15% of the report) for numeric datapoints
  -1.5 found by the auditor pass only (pass 1 said not disclosed)
  -1  value differs from the majority of other candidates (outlier)
  -0.5 calculated from printed inputs (a printed figure is preferred)
  +1  calculated share whose printed parts (e.g. men + women) sum to the report's total employees
A calculated share of total employees whose denominator is not a total-employees figure found in the report fails the check.
Ties: later page (appendix data tables usually sit at the back) wins for numeric; earlier page for Y/N and text.
Everything else becomes supporting (qc_primary=false) and is listed on the primary's QC row.

  export DATABASE_URL=...
  python3 -I pipeline/finalize.py --run run_xxx
"""
import argparse, json, os, sys, uuid, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import db, load_taxonomy, table_score, recording_scale, DOC_LEVEL, MANUAL_FALLBACK  # noqa: E402

MAX_CALC_INPUTS = 12
TIE_TO_TOTAL = {"I01"}      # share of total employees: the denominator must be a total-employees figure found in the same report


def reset_cross_checks(cur, run_id):
    """Cross-row checks below fail a row by clearing a gate and adding a bracketed note. They depend on the other candidates, so
    every run starts by undoing them; otherwise each re-run would knock out the current best candidate and promote the next."""
    docs = "doc_id in (select unnest(doc_ids) from extraction_runs where run_id=%s) and qc_status='pending' and source_kind='page'"
    q_marks = r" \[(not published: (other pages give|permanent|[0-9]+ inputs|the two passes)[^\]]*|denominator [^\]]*|other pages give [^\]]*)\]"
    cur.execute(f"""update extractions set gate_quote = case when boundary_note ~ %s then true else gate_quote end,
                      boundary_note = regexp_replace(boundary_note, %s, '', 'g')
                    where {docs} and boundary_note ~ %s""",
                (r" \[(not published: (other pages give|permanent|[0-9]+ inputs|the two passes)|denominator )", q_marks, run_id, q_marks))
    u_marks = r" \[not published: [^\]]*(recording scale|trillion rupiah)[^\]]*\]"
    cur.execute(f"update extractions set gate_unit = null, boundary_note = regexp_replace(boundary_note, %s, '', 'g') where {docs} and boundary_note ~ %s",
                (u_marks, run_id, u_marks))
    cur.execute(f"update extractions set qc_rank_reason = replace(qc_rank_reason, '; CONSISTENCY CHECK FAILED', '') where {docs} and qc_rank_reason like '%%CONSISTENCY CHECK FAILED%%'",
                (run_id,))


def rank_candidates(cur, run_id):
    reset_cross_checks(cur, run_id)
    cur.execute("""select e.pair_id::text, e.ticker, e.indicator_id, e.period_fy, e.page, e.pass_no, e.disclosed, e.agreement,
                          e.gate_quote, e.gate_period, e.gate_unit, e.model_confidence, e.value_normalised, e.value_text, e.value_bool,
                          i.value_type, e.doc_id, d.page_count, e.raw_json, e.quote, i.unit_default, x.prompt_version
                   from extractions e join indicators i using (indicator_id) join documents d using (doc_id) join extraction_runs x using (run_id)
                   where e.doc_id in (select unnest(doc_ids) from extraction_runs where run_id=%s) and e.source_kind='page' and e.qc_status='pending'
                   order by e.pair_id, e.pass_no""", (run_id,))
    pairs = {}
    for r in cur.fetchall():
        p = pairs.setdefault(r[0], {"pair_id": r[0], "ticker": r[1], "iid": r[2], "fy": r[3], "page": r[4], "vt": r[15],
                                    "doc": r[16], "n_pages": r[17] or 300, "rec_unit": r[20], "pv": r[21] or "", "passes": {}})
        raw = r[18] if isinstance(r[18], dict) else (json.loads(r[18]) if r[18] else {})
        p["passes"][r[5]] = {"disclosed": r[6], "agreement": r[7], "gq": r[8], "gp": r[9], "gu": r[10], "conf": r[11],
                             "num": r[12], "text": r[13], "bool": r[14], "pass_no": r[5],
                             "calc": raw.get("calc"), "den_parts": len(raw.get("calc_denominator") or []),
                             "n_inputs": len(raw.get("calc_numerator") or []) + len(raw.get("calc_denominator") or []), "quote": r[19],
                             "transcribed": bool(raw.get("quote_check"))}
    # A page read again with a newer method: the newer reading stands, the older one is no longer a candidate.
    newest = {}
    for p in pairs.values():
        k = (p["doc"], p["page"], p["iid"]); newest[k] = max(newest.get(k, ""), p["pv"])
    stale = [pid for pid, p in pairs.items() if p["pv"] < newest[(p["doc"], p["page"], p["iid"])]]
    if stale:
        cur.execute("""update extractions set qc_primary=false, qc_rank=null, qc_rank_reason='replaced by a newer reading of the same page'
                       where pair_id = any(%s::uuid[])""", (stale,))
        for pid in stale: del pairs[pid]
    # Both passes report the same figure but only the second pass quoted it verbatim: the verified quote stands for the pair.
    for p in pairs.values():
        a, b = p["passes"].get(1), p["passes"].get(2)
        if not (a and b and p["vt"] == "numeric" and a["disclosed"] and b["disclosed"] and a["agreement"] == "agree"): continue
        if a["gq"] is False and b["gq"] is True and not a.get("calc") and not b.get("calc") and b.get("quote") and not b.get("transcribed"):
            cur.execute("""update extractions set quote=%s, gate_quote=true, boundary_note = coalesce(boundary_note,'') || ' [quote from the second pass]'
                           where pair_id=%s and pass_no=1""", (b["quote"], p["pair_id"]))
            a["gq"] = True; a["quote"] = b["quote"]
    groups = collections.defaultdict(list)
    for p in pairs.values():
        p1 = p["passes"].get(1) or next(iter(p["passes"].values()))
        p2 = p["passes"].get(2)
        if not p1["disclosed"] and not (p2 and p2["disclosed"]): continue
        p["lead"] = p1 if p1["disclosed"] else p2          # the pass whose values are shown; pass 2 only when pass 1 found nothing
        groups[(p["ticker"], p["iid"], p["fy"])].append(p)
    # Money recorded in millions or billions: a figure smaller than one recording unit means the scale word was missed.
    for p in pairs.values():
        scale = recording_scale(p.get("rec_unit") or "") if p["vt"] == "numeric" else 1.0
        if scale <= 1: continue
        for ps in p["passes"].values():
            if ps["disclosed"] and ps["num"] is not None and 0 < abs(float(ps["num"])) < scale and ps["gu"] is not False:
                ps["gu"] = False
                cur.execute("update extractions set gate_unit=false, boundary_note = coalesce(boundary_note,'') || %s where pair_id=%s and pass_no=%s",
                            (f" [not published: {float(ps['num']):g} is below one unit of the recording scale ({p['rec_unit']}); a scale word was probably missed]",
                             p["pair_id"], ps["pass_no"]))
    # Rupiah figures above 5,000 trillion are larger than any listed company's balance sheet: a separator was read as thousands.
    for p in pairs.values():
        if p["vt"] != "numeric" or "idr" not in (p.get("rec_unit") or "").lower(): continue
        for ps in p["passes"].values():
            if ps["disclosed"] and ps["num"] is not None and abs(float(ps["num"])) > 5e15 and ps["gu"] is not False:
                ps["gu"] = False
                cur.execute("update extractions set gate_unit=false, boundary_note = coalesce(boundary_note,'') || %s where pair_id=%s and pass_no=%s",
                            (" [not published: above 5,000 trillion rupiah; a decimal point was probably read as a thousands separator]", p["pair_id"], ps["pass_no"]))
    # Calculated figures: both passes must reach the same figure, and the calculation must be small enough to check by eye.
    for p in pairs.values():
        for ps in p["passes"].values():
            if not (ps["disclosed"] and ps.get("calc") and ps["gq"]): continue
            why = (f"{ps['n_inputs']} inputs, more than {MAX_CALC_INPUTS}: needs a reviewer" if ps["n_inputs"] > MAX_CALC_INPUTS
                   else "the two passes did not calculate the same figure" if ps["agreement"] != "agree" else None)
            if why:
                ps["gq"] = False
                cur.execute("update extractions set gate_quote=false, boundary_note = coalesce(boundary_note,'') || %s where pair_id=%s and pass_no=%s",
                            (f" [not published: {why}]", p["pair_id"], ps["pass_no"]))
    # Tie-out: a calculated share of total employees must divide by a reported total-employees figure for the same document.
    totals = collections.defaultdict(set)
    for (ticker, iid, fy), cands in groups.items():
        if iid != "G10": continue
        for p in cands:
            if p["lead"]["gq"] and p["lead"]["num"] is not None: totals[p["doc"]].add(float(p["lead"]["num"]))
    for (ticker, iid, fy), cands in groups.items():
        if iid not in TIE_TO_TOTAL: continue
        for p in cands:
            known = totals.get(p["doc"]) or set()
            for ps in p["passes"].values():
                c = ps.get("calc")
                if not (ps["disclosed"] and c and c.get("den_total") is not None and known): continue
                if any(abs(float(c["den_total"]) - t) < 0.5 for t in known):
                    ps["tied"] = ps["den_parts"] >= 2
                elif ps["gq"]:
                    ps["gq"] = False
                    cur.execute("""update extractions set gate_quote=false,
                                     boundary_note = coalesce(boundary_note,'') || %s where pair_id=%s and pass_no=%s""",
                                (f" [denominator {c['den_total']:g} is not a total-employees figure found in the report ({', '.join(f'{t:g}' for t in sorted(known))})]",
                                 p["pair_id"], ps["pass_no"]))
    # Total employees: a figure equal to permanent + contract from the same report is the workforce total, not some other count.
    parts = collections.defaultdict(lambda: {"J01": set(), "J02": set()})
    for (ticker, iid, fy), cands in groups.items():
        if iid in ("J01", "J02"):
            for p in cands:
                if p["lead"]["gq"] and p["lead"]["num"] is not None: parts[(ticker, fy)][iid].add(float(p["lead"]["num"]))
    sums = {k: {a + b for a in v["J01"] for b in v["J02"]} for k, v in parts.items()}
    page_text = {}
    def tscore(doc, page):
        if (doc, page) not in page_text:
            cur.execute("select text from document_pages where doc_id=%s and page=%s", (doc, page))
            r = cur.fetchone(); page_text[(doc, page)] = table_score(r[0]) if r else 0.0
        return page_text[(doc, page)]

    def value_of(p):
        p1 = p["lead"]
        return p1["num"] if p["vt"] == "numeric" else (p1["bool"] if p["vt"] == "boolean" else (p1["text"] or "").strip().lower())

    n_primary = 0; primaries = collections.defaultdict(dict)
    for key, cands in groups.items():
        vals = [value_of(p) for p in cands]
        majority = collections.Counter(v for v in vals if v is not None).most_common(1)
        maj = majority[0][0] if majority and majority[0][1] > 1 else None
        scored = []
        for p in cands:
            p1 = p["lead"]; s, why = 0.0, []
            if p1["agreement"] == "agree": s += 3; why.append("passes agree")
            if p1 is not p["passes"].get(1): s -= 1.5; why.append("found by auditor pass only")
            if p1["gq"]: s += 2; why.append("quote verified")
            if p1["gp"]: s += 1; why.append("year ok")
            if p1["gu"]: s += 1; why.append("unit ok")
            if p1["gq"] is False: why.append("CALCULATION CHECK FAILED" if p1.get("calc") else "QUOTE NOT ON PAGE")
            if p1.get("calc") and p1["gq"]: s -= 0.5; why.append("calculated from printed inputs")   # a printed figure wins a tie
            if p1.get("tied"): s += 1; why.append("parts sum to total employees")
            if p["iid"] == "G10" and p1["num"] is not None and any(abs(float(p1["num"]) - t) < 0.5 for t in sums.get((p["ticker"], p["fy"]), ())):
                s += 3; why.append("equals permanent + contract"); p1["anchored"] = True
            ts = tscore(p["doc"], p["page"])
            if p["vt"] == "numeric":
                s += 1.5 * ts; why.append(f"table-likeness {ts:.2f}")
                if p["page"] <= 0.15 * p["n_pages"]: s -= 2; why.append("highlights section")
            s += float(p1["conf"] or 0)
            if maj is not None and value_of(p) != maj and not p1.get("anchored"): s -= 1; why.append("differs from other pages")
            tie = p["page"] if p["vt"] == "numeric" else -p["page"]
            scored.append((s, tie, p, "; ".join(why)))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        # A calculated figure that another page contradicts: held back when the gap is material and the parts do not tie to the total.
        top = scored[0][2]; lead = top["lead"]
        if lead.get("calc") and lead["gq"] and not lead.get("tied"):
            anchored = bool(lead.get("anchored"))
            v0 = float(value_of(top))
            others = [(q["page"], float(value_of(q))) for _, _, q, _ in scored[1:]
                      if q["lead"]["gq"] and q["page"] != top["page"] and value_of(q) is not None and abs(float(value_of(q)) - v0) > 1e-9]
            if others:
                note = "other pages give " + ", ".join(f"{v:g} (p.{pg})" for pg, v in sorted(set(others)))
                if not anchored and any(abs(v - v0) > max(0.5, 0.01 * abs(v0)) for _, v in others):
                    cur.execute("update extractions set gate_quote=false, boundary_note = coalesce(boundary_note,'') || %s where pair_id=%s",
                                (f" [not published: {note}]", top["pair_id"]))
                    scored[0] = (scored[0][0], scored[0][1], top, scored[0][3] + "; CALCULATION CHECK FAILED: " + note)
                else:
                    cur.execute("""update extractions set boundary_note = coalesce(boundary_note,'') || %s
                                   where pair_id=%s and position(%s in coalesce(boundary_note,'')) = 0""", (f" [{note}]", top["pair_id"], note))
        primaries[(key[0], key[2])][key[1]] = scored[0][2]
        for rank, (s, _, p, why) in enumerate(scored, start=1):
            cur.execute("update extractions set qc_primary=%s, qc_rank=%s, qc_rank_reason=%s where pair_id=%s",
                        (rank == 1, rank, f"score {s:.2f}: {why}", p["pair_id"]))
        n_primary += 1
    # Permanent + contract employees cannot exceed total employees. When they do, one of the three is misread: neither part is published.
    for (ticker, fy), prim in primaries.items():
        g, j1, j2 = prim.get("G10"), prim.get("J01"), prim.get("J02")
        if not (g and j1 and j2 and all(x["lead"]["gq"] and x["lead"]["num"] is not None for x in (g, j1, j2))): continue
        tot, a, b = (float(x["lead"]["num"]) for x in (g, j1, j2))
        if a + b > tot * 1.005:
            note = f" [not published: permanent {a:g} + contract {b:g} = {a + b:g}, above total employees {tot:g}]"
            for x in (j1, j2):
                cur.execute("""update extractions set gate_quote=false, boundary_note = coalesce(boundary_note,'') || %s
                               where pair_id=%s and position('above total employees' in coalesce(boundary_note,'')) = 0""", (note, x["pair_id"]))
                cur.execute("update extractions set qc_rank_reason = qc_rank_reason || '; CONSISTENCY CHECK FAILED' where pair_id=%s and position('CONSISTENCY' in qc_rank_reason) = 0", (x["pair_id"],))
    # a gap / manual row is withdrawn once a page candidate exists for the same datapoint
    cur.execute("""update extractions g set qc_status='rejected', qc_by='pipeline', qc_at=now(), qc_reason_code='other', qc_primary=false,
                     qc_note='withdrawn: a page candidate was found in a later run'
                   where g.source_kind in ('gap','manual') and g.qc_status='pending'
                     and g.doc_id in (select unnest(doc_ids) from extraction_runs where run_id=%s)
                     and exists (select 1 from extractions p where p.ticker=g.ticker and p.indicator_id=g.indicator_id and p.period_fy=g.period_fy
                                 and p.source_kind='page' and p.qc_primary and p.qc_status='pending')""", (run_id,))
    # non-disclosed page rows: never primary
    cur.execute("""update extractions set qc_primary=false where doc_id in (select unnest(doc_ids) from extraction_runs where run_id=%s)
                   and source_kind='page' and qc_status='pending' and qc_primary is null""", (run_id,))
    return n_primary, len(pairs)


def add_gap_and_doc_rows(cur, run_id, taxonomy):
    cur.execute("select doc_ids from extraction_runs where run_id=%s", (run_id,)); docs = cur.fetchone()[0]
    n_gap = n_doc = 0
    for doc_id in docs:
        cur.execute("select ticker, fiscal_year, doc_type, title, source_url, source_tier from documents where doc_id=%s", (doc_id,))
        ticker, fy, dtype, title, url, tier = cur.fetchone()
        if tier == 2: continue          # website only fills gaps; the report run already produced gap and document rows
        cur.execute("""select indicator_id from extractions where ticker=%s and period_fy=%s and qc_primary and qc_status in ('pending','approved','corrected')
                       union select indicator_id from observations where ticker=%s and period_fy=%s and superseded_by is null
                                                                         and review_state='reviewed'""",
                    (ticker, fy, ticker, fy))
        covered = {r[0] for r in cur.fetchall()}
        for ind in taxonomy:
            iid = ind["indicator_id"]
            if iid in covered: continue
            kind = DOC_LEVEL.get(iid) or ("manual" if iid in MANUAL_FALLBACK else None)
            cur.execute("""select 1 from extractions where ticker=%s and period_fy=%s and indicator_id=%s and source_kind in ('gap','rule','manual')
                           and qc_status='pending'""", (ticker, fy, iid))
            if cur.fetchone(): continue
            pair_id = str(uuid.uuid4())
            if kind == "rule":
                cur.execute("select doc_type from documents where ticker=%s and fiscal_year=%s and storage_path is not null", (ticker, fy))
                types = {r[0] for r in cur.fetchall()}
                if iid == "G01":
                    vb, vt, q = ("sustainability_report" in types or "annual_report" in types), None, f"Document on record: {title or doc_id}"
                    cur.execute("""insert into extractions (run_id, doc_id, ticker, indicator_id, period_fy, page, pass_no, pair_id, value_bool, value_text,
                                     quote, model_confidence, disclosed, agreement, gate_quote, gate_period, source_kind, qc_primary, qc_rank, qc_rank_reason, boundary_note)
                                   values (%s,%s,%s,%s,%s,0,1,%s,%s,%s,%s,1.0,true,'single',true,true,'rule',true,1,'derived from documents table',
                                           'Rule: Y when a sustainability or annual report for the year is on record')""",
                                (run_id, doc_id, ticker, iid, fy, pair_id, vb, "Y" if vb else "N", q))
                elif iid == "G02":
                    val = "Standalone" if "sustainability_report" in types and "annual_report" not in types else ("Both" if "sustainability_report" in types else "Integrated")
                    cur.execute("""insert into extractions (run_id, doc_id, ticker, indicator_id, period_fy, page, pass_no, pair_id, value_text,
                                     quote, model_confidence, disclosed, agreement, gate_quote, gate_period, gate_unit, source_kind, qc_primary, qc_rank, qc_rank_reason, boundary_note)
                                   values (%s,%s,%s,%s,%s,0,1,%s,%s,%s,0.6,true,'single',true,true,true,'rule',true,1,'derived from documents table',
                                           'Rule: from documents on record only; Both requires an AR sustainability section the pipeline has not checked')""",
                                (run_id, doc_id, ticker, iid, fy, pair_id, val, f"Documents on record: {', '.join(sorted(types))}"))
                n_doc += 1
            elif kind == "manual":
                cur.execute("""insert into extractions (run_id, doc_id, ticker, indicator_id, period_fy, page, pass_no, pair_id, quote, model_confidence,
                                 disclosed, agreement, source_kind, qc_primary, qc_rank, qc_rank_reason, boundary_note)
                               values (%s,%s,%s,%s,%s,0,1,%s,'',0,false,'single','manual',true,1,'external source — reviewer enters',
                                       %s)""",
                            (run_id, doc_id, ticker, iid, fy, pair_id, f"External source: {ind.get('typical_reference') or 'see methodology'}. Enter Result, Source URL in Notes."))
                n_doc += 1
            else:
                cur.execute("""insert into extractions (run_id, doc_id, ticker, indicator_id, period_fy, page, pass_no, pair_id, quote, model_confidence,
                                 disclosed, agreement, source_kind, qc_primary, qc_rank, qc_rank_reason, boundary_note)
                               values (%s,%s,%s,%s,%s,0,1,%s,'',0,false,'single','gap',true,1,'no candidate page in the document',
                                       'Not found in the report by keyword triage or the model. Confirm (Approve as Not disclosed) or enter the page and value (Corrected).')""",
                            (run_id, doc_id, ticker, iid, fy, pair_id))
                n_gap += 1
    return n_gap, n_doc


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--run", required=True); ap.add_argument("--out", default=None); a = ap.parse_args()
    with db() as conn, conn.cursor() as cur:
        _, taxonomy = load_taxonomy(cur)
        n_primary, n_pairs = rank_candidates(cur, a.run)
        n_gap, n_doc = add_gap_and_doc_rows(cur, a.run, taxonomy)
        conn.commit()
    print(f"run {a.run}: {n_pairs} candidate pairs -> {n_primary} primary rows; {n_gap} gap rows; {n_doc} document-level rows")


if __name__ == "__main__":
    main()
