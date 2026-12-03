"""Checks: company disclosures set against outside sources. Writes lib/checks.json, read by the company pages.

Labels (definitions on the Method page)
  checked           an outside figure for the same thing and year agrees within the threshold
  differs           it does not; "reason" says why when the cause is known (boundary, demerger, contractor volumes)
  outside_estimate  an independent figure that is not like for like (GEM workforce, GEM methane where nothing is disclosed)
  pending           the comparison is designed but one side is not read or downloaded yet

Thresholds: production 5%; methane 25% (GEM's figure is an emission-factor estimate); workforce is only flagged when one
side is more than twice the other.

Production: GEM's annual output of the mines the company holds at least 50% of (the mines it consolidates), summed; a
year is compared only when GEM has a figure for every one of those mines. GEM compiles output from company filings and
government data, so a match is consistency, not independent proof; the Method page says so.
"""
import csv, json, re
from pathlib import Path

RUN = Path("lib/ce/run_full.json"); GOLD = Path("taxonomy/climate-emissions/gold.json")
GEM = Path("lib/wgj/gem.json"); PROD = Path("taxonomy/workers-green-jobs/gem/production.csv")
MINES = Path("taxonomy/workers-green-jobs/gem/mines.csv"); WGJ = Path("lib/wgj/analysis.json")
OUT = Path("lib/checks.json")
YEARS = ["2022", "2023", "2024", "2025"]
CONTRACTORS = {"DOID", "MYOH", "PTRO"}   # mining contractors: the volume they report is moved for clients, not their own mines
GEM_SRC = {"label": "Global Energy Monitor, Global Coal Mine Tracker (August 2026)", "url": "https://globalenergymonitor.org/projects/global-coal-mine-tracker/"}
NOTES = {  # known reasons a comparison differs, by (ticker, check, year); year None = every year
    ("ADRO", "production", None): "ADRO's own report counts the group before the 2024 demerger in 2022; GEM's mines for ADRO are the Adaro Minerals mines it holds now.",
    ("HRUM", "workforce", None): "HRUM's employee count includes its nickel subsidiaries; GEM counts coal-mine sites only.",
    ("AADI", "production", None): "GEM still files these mines under Alamtri; they are assigned to AADI here after the 2024 demerger.",
}


def num(raw, unit):
    """Report figures come with mixed separators ('47,19', '3.625.466', '53,454,837**'). Returns million tonnes."""
    s = re.sub(r"[^\d.,]", "", str(raw)); u = str(unit).lower()
    if not s: return None
    if re.fullmatch(r"\d{1,3}(\.\d{3})+,\d+", s): s = s.replace(".", "").replace(",", ".")   # 379.756,94
    elif re.fullmatch(r"\d{1,3}(\.\d{3}){2,}", s): s = s.replace(".", "")
    elif re.fullmatch(r"\d{1,3}(,\d{3})+", s): s = s.replace(",", "")
    elif re.fullmatch(r"\d+,\d{1,2}", s): s = s.replace(",", ".")
    else: s = s.replace(",", "")
    try: v = float(s)
    except ValueError: return None
    million = any(k in u for k in ("million", "juta", "mt")) and not re.search(r"\bton(s|nes)?\)?\*?$", u.replace("million", "").strip()) or v < 1000
    return v if million else v / 1e6


def cells(run, t, ind):
    for b in run.get(t, {}).get("blocks", []):
        for r in b["rows"]:
            if r["id"] == ind: return r["years"]
    return {}


def note(t, check, year):
    return NOTES.get((t, check, year)) or NOTES.get((t, check, None))


def main():
    run = json.loads(RUN.read_text()); gem = json.loads(GEM.read_text())["companies"]
    gold = {(g["ticker"], g["id"], str(g["fy"])): g for g in json.loads(GOLD.read_text())["items"]}
    prod = {r["GEM Mine ID"]: r for r in csv.DictReader(PROD.open())}
    mines = {r["GEM Mine ID"]: r for r in csv.DictReader(MINES.open())}
    wgj = json.loads(WGJ.read_text())
    out = {}
    for t, g in gem.items():
        rows = []
        cons = [m for m in g["mines"] if m["share"] != "unknown" and m["share"] >= 0.5 and str(m["status"]).lower() == "operating"]

        # ---- coal production
        rep = cells(run, t, "OP01")
        for y in YEARS:
            c = rep.get(y)
            r_v = num(c["value"], c.get("unit")) if c and c.get("state") == "ok" else None
            gd = gold.get((t, "OP01", y))
            if gd and gd["value"] is not None: r_v = gd["value"] / (1e6 if gd.get("unit") == "t" else 1)
            # GEM output per consolidated mine for the year (historic sheet, else the tracker's latest figure when it is for
            # that year); compared only when mines without a figure make up at most 10% of the company's GEM output
            got, miss_w, tot_w = 0.0, 0.0, 0.0
            for m in cons:
                h = prod.get(m["id"], {}).get(f"Coal Output (Annual, Mt) {y}")
                mm = mines[m["id"]]; latest = float(mm["Production (Mtpa)"]) if mm["Production (Mtpa)"] not in ("", None) else 0.0
                if h in (None, "", "-") and mm["Year of Production"] not in ("", None) and str(int(float(mm["Year of Production"]))) == y: h = latest
                w = latest; tot_w += w
                if h in (None, "", "-"): miss_w += w
                else: got += float(h)
            g_v = got if cons and got and tot_w and miss_w / tot_w <= 0.10 else None
            if r_v is None and g_v is None: continue
            row = {"topic": "climate-emissions", "check": "production", "item": "Coal production", "year": int(y), "unit": "Mt",
                   "report": round(r_v, 2) if r_v is not None else None, "reportRef": c.get("ref") if c else None,
                   "outside": round(g_v, 2) if g_v is not None else None, "outsideBasis": f"GEM, {len(cons)} mine{'s' if len(cons) != 1 else ''} held 50% or more",
                   "source": GEM_SRC}
            if t in CONTRACTORS:
                row.update(label="pending", reason="Contractor: the volume reported is moved for clients, so GEM's mine output is not comparable.", outside=None)
            elif r_v is None: row.update(label="pending", reason="The report's figure for this year is not read.")
            elif g_v is None: row.update(label="pending", reason="GEM has no output for this year for mines making more than 10% of the company's coal.")
            else:
                d = abs(r_v - g_v) / max(r_v, g_v)
                row.update(label="checked" if d <= 0.05 else "differs", gap=round(100 * (r_v - g_v) / g_v, 1),
                           reason=None if d <= 0.05 else (note(t, "production", int(y)) or (gd and gd.get("verdict") == "break" and gd.get("note")) or None))
            rows.append(row)

        # ---- fugitive methane: GEM estimate for consolidated mines against the report's EM10
        # GEM gives this column in million tonnes CO2e
        g_m = 1e6 * sum(float(mines[m["id"]]["CMM Emissions (CO2e 100 years)"] or 0) for m in cons if mines[m["id"]]["CMM Emissions (CO2e 100 years)"] not in ("", None))
        em = cells(run, t, "EM10"); y_m = max([y for y in YEARS if em.get(y, {}).get("state") == "ok"], default=None)
        if g_m or y_m:
            r_m = num(em[y_m]["value"], "t") * 1e6 if y_m else None
            row = {"topic": "climate-emissions", "check": "methane", "item": "Fugitive methane", "year": int(y_m) if y_m else None, "unit": "tCO2e",
                   "report": round(r_m) if r_m else None, "reportRef": em[y_m].get("ref") if y_m else None,
                   "outside": round(g_m) if g_m else None, "outsideBasis": "GEM estimate, 100-year warming potential, consolidated mines", "source": GEM_SRC}
            if r_m and g_m:
                d = abs(r_m - g_m) / max(r_m, g_m)
                row.update(label="checked" if d <= 0.25 else "outside_estimate", gap=round(100 * (r_m - g_m) / g_m, 1),
                           reason=None if d <= 0.25 else "GEM's figure is an emission-factor estimate; differences beyond 25% are shown, not judged.")
            else:
                row.update(label="outside_estimate", reason="The report does not disclose fugitive methane; GEM's estimate is the only figure." if g_m and not r_m else "GEM has no estimate for these mines.")
            rows.append(row)

        # ---- workforce: report employees plus contractors against GEM's mine workforce
        a = wgj.get(t)
        if a and g["operating"]:
            ch = next((c for c in a["charts"] if c["id"] == "gem_workforce"), None)
            if ch:
                xs = dict(zip(ch["x"], ch["series"][0]["values"]))
                rep_w = sum(v for k, v in xs.items() if "report" in k)
                g_w = g["workforceGross"]
                ratio = max(rep_w, g_w) / min(rep_w, g_w) if rep_w and g_w else None
                rows.append({"topic": "workers-green-jobs", "check": "workforce", "item": "Workers (employees and contractor workers)", "year": a["years"][1], "unit": "people",
                             "report": round(rep_w) if rep_w else None, "outside": g_w, "outsideBasis": f"GEM, {g['operating']} operating mines, {g['workforceEstimated']} modelled",
                             "source": GEM_SRC, "label": "differs" if ratio and ratio > 2 else "outside_estimate",
                             "reason": note(t, "workforce", None) or ("Not like for like: the report covers the whole group, GEM covers mine sites and is partly modelled." if ratio and ratio > 2 else "Within a factor of two; not like for like, so no match is claimed.")})

        # ---- designed, not yet available
        rows.append({"topic": "climate-emissions", "check": "scope1", "item": "Scope 1 emissions against Climate TRACE", "label": "pending", "reason": "Climate TRACE download not run yet."})
        rows.append({"topic": "climate-emissions", "check": "coverage", "item": "Mines covered by the report", "label": "pending",
                     "reason": f"GEM lists {g['operating']} operating mine{'s' if g['operating'] != 1 else ''}; the report's own list of mines is not read yet.", "outside": g["operating"]})
        order = {"differs": 0, "checked": 1, "outside_estimate": 2, "pending": 3}
        rows.sort(key=lambda r: (order[r["label"]], r["item"], -(r.get("year") or 0)))
        out[t] = rows
        lab = {k: sum(r["label"] == k for r in rows) for k in order}
        print(f"{t}: {lab}")
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
