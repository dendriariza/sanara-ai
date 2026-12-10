"""Join per-site results from satellite_land.py into lib/satellite.json. A latest-only result updates just the picture date.

  python3 -I pipeline/satellite_merge.py out/
"""
import json, sys
from pathlib import Path

OUT = Path("lib/satellite.json")
CREDIT = "Contains modified Copernicus Sentinel data"
METHOD = {"res": 20, "bare": 0.30, "veg": 0.50, "minObs": 2, "season": "June to October", "imagery": "Sentinel-2 L2A, Microsoft Planetary Computer"}


def main():
    d = json.loads(OUT.read_text()) if OUT.exists() else {"credit": CREDIT, "method": METHOD, "sites": {}}
    d["credit"], d["method"] = CREDIT, METHOD
    for f in sorted(Path(sys.argv[1]).glob("*/*.json")):   # one result file per site folder; cache files below are not results
        for site, res in json.loads(f.read_text()).items():
            if res.get("empty"):
                d["sites"].pop(site, None)
                d.setdefault("splitAway", {})[site] = {k: res[k] for k in ("ticker", "mines", "sharedHa", "why")}
                for png in Path("public/satellite").glob(f"{site}_*.png"): png.unlink()
                print(site, "has no ground of its own", file=sys.stderr); continue
            if set(res) == {"latest"}:
                if site in d["sites"]: d["sites"][site]["latest"] = res["latest"]
            else:
                d["sites"][site] = res; d.get("splitAway", {}).pop(site, None)
            print(site, "merged", file=sys.stderr)
    # drop sites no longer watched (skipped or redrawn under another id), with their pictures and cache
    aoi = Path("taxonomy/climate-emissions/satellite/aoi.geojson")
    if aoi.exists():
        import shutil
        live = {f["properties"]["site"] for f in json.loads(aoi.read_text())["features"]}
        for site in [k for k in d["sites"] if k not in live]:
            del d["sites"][site]; print(site, "dropped", file=sys.stderr)
            for png in Path("public/satellite").glob(f"{site}_*.png"): png.unlink()
            shutil.rmtree(Path("taxonomy/climate-emissions/satellite/cache") / site, ignore_errors=True)
        d["skipped"] = json.loads(aoi.read_text()).get("skipped", [])
    OUT.write_text(json.dumps(d, indent=1))


if __name__ == "__main__":
    main()
