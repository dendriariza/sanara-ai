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
    for f in sorted(Path(sys.argv[1]).rglob("*.json")):
        for site, res in json.loads(f.read_text()).items():
            if set(res) == {"latest"}:
                if site in d["sites"]: d["sites"][site]["latest"] = res["latest"]
            else:
                d["sites"][site] = res
            print(site, "merged", file=sys.stderr)
    OUT.write_text(json.dumps(d, indent=1))


if __name__ == "__main__":
    main()
