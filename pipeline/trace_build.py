"""Climate TRACE emissions per company: the coal mines and power plants each company holds, by year. Writes lib/trace.json.

Input  taxonomy/climate-emissions/trace/ (Indonesian rows of the Climate TRACE release, written by pipeline/trace_fetch.py)
Method Climate TRACE attaches GEM ownership paths to each asset ("Parent -> ... -> Company [x%] -> ... -> Asset [y%]"). A company
       holds an asset when its listed entity is on a path; its share is the product of the shares below it, summed over distinct
       routes, as for the GEM mines. Two views per year:
         consolidated  assets it holds 50% or more of, counted in full (the boundary a company normally reports Scope 1 on)
         equity        every asset at its share
       Mines: coal-mining sources (fugitive methane, plus mine-site combustion where Climate TRACE models it).
       Plants: electricity-generation sources. CO2e on a 100-year basis, tonnes.
"""
import csv, json, re, sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from gem_build import ENTITIES as _E
ENTITIES = {**_E, "PLN": ["PT PLN (Persero)"]}   # the state utility: power only, not listed

DIR = Path("taxonomy/climate-emissions/trace"); OUT = Path("lib/trace.json")
YEARS = ["2021", "2022", "2023", "2024", "2025"]   # 2026 is a part year


def norm(s): return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def share_below(path, names):
    """Share of the asset held through this path by the first node matching names; None if not on the path or unknown."""
    nodes = [n.strip() for n in path.split("->")]
    for i, n in enumerate(nodes):
        if norm(re.sub(r"\s*\[[^\]]*\]$", "", n)) in names:
            s = 1.0
            for m in nodes[i + 1:]:
                p = re.search(r"\[([\d.]+)%\]$", m)
                if not p: return "unknown"
                s *= float(p.group(1)) / 100
            return s
    return None


def load(sub):
    em = defaultdict(dict); names = {}
    f = next(DIR.glob(f"{sub}_emissions_sources_v*.csv"))
    for r in csv.DictReader(f.open()):
        if r["gas"] == "co2e_100yr" and r["year"] in YEARS:
            em[r["source_id"]][r["year"]] = float(r["emissions_quantity_sum"] or 0); names[r["source_id"]] = r["source_name"]
    own = defaultdict(list)
    for r in csv.DictReader(next(DIR.glob(f"{sub}_emissions_sources_ownership_v*.csv")).open()):
        own[r["source_id"]].append(r["ownership_path"])
    return em, names, own


def main():
    manifest = json.loads((DIR / "manifest.json").read_text())
    out = {"source": {"label": f"Climate TRACE {manifest.get('version', '')} (CC BY 4.0)", "url": "https://climatetrace.org/"}, "years": YEARS, "companies": {}}
    data = {"mines": load("coal-mining"), "plants": load("electricity-generation")}
    admr_ids = set()
    for t, ents in sorted(ENTITIES.items(), key=lambda x: {"ADMR": 0, "ADRO": 1}.get(x[0], 2)):   # ADMR first: its mines stay with ADRO after the demerger
        names = {norm(n) for n in ents}
        c = {}
        for kind, (em, nm, own) in data.items():
            assets = []
            for sid, paths in own.items():
                routes = {}
                for p in paths:
                    s = share_below(p, names)
                    if s is None: continue
                    key = p.split("->")[0]   # distinct routes: one per top parent
                    routes[key] = s
                if not routes: continue
                known = [s for s in routes.values() if s != "unknown"]
                share = min(1.0, max(known)) if known else None   # the same holding seen from several top parents: take it once
                assets.append({"id": sid, "name": nm.get(sid, sid), "share": share, "co2e": em.get(sid, {})})
            # Climate TRACE, like GEM, still files Adaro's thermal mines under Alamtri (ADRO). After the 2024 demerger ADRO holds coal
            # through Adaro Minerals (ADMR); its other mines are reassigned to Adaro Andalan (AADI), as on the GEM checks.
            if kind == "mines" and t == "ADMR": admr_ids.update(a["id"] for a in assets)
            if kind == "mines" and t == "ADRO":
                moved = [a for a in assets if a["id"] not in admr_ids]; assets = [a for a in assets if a["id"] in admr_ids]
                out.setdefault("_aadi", moved)
            if kind == "mines" and t == "AADI" and not assets: assets = out.pop("_aadi", [])
            cons = [a for a in assets if a["share"] is not None and a["share"] >= 0.5]
            c[kind] = {"assets": len(assets), "consolidated": len(cons),
                       "consolidatedByYear": {y: round(sum(a["co2e"].get(y, 0) for a in cons)) for y in YEARS},
                       "equityByYear": {y: round(sum(a["co2e"].get(y, 0) * (a["share"] or 0) for a in assets)) for y in YEARS},
                       "list": sorted(({"name": a["name"], "share": a["share"], "co2e2025": round(a["co2e"].get("2025", 0))} for a in assets), key=lambda a: -a["co2e2025"])}
        out["companies"][t] = c
        if c["mines"]["assets"] or c["plants"]["assets"]:
            print(t, f"mines {c['mines']['assets']} ({c['mines']['consolidated']} consolidated) {c['mines']['consolidatedByYear']['2025']:,} t",
                  f"plants {c['plants']['assets']} ({c['plants']['consolidated']}) {c['plants']['consolidatedByYear']['2025']:,} t", file=sys.stderr)
    OUT.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
