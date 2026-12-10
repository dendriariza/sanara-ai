"""Tree cover lost each year inside each watched mine outline, from Hansen et al. Global Forest Change. Runs on GitHub Actions.

Source  Hansen/UMD/Google/USGS/NASA, Global Forest Change 2000-2025 v1.13, CC BY 4.0 (Hansen et al. 2013, Science 342: 850-53).
        Read over HTTP, one window per outline, from the 10x10 degree granules (no full download).
Method  A 30 m cell counts as tree cover when tree canopy in 2000 was at least TREE percent; lossyear gives the year the cover was
        lost (value v = year 2000 + v). Hectares lost per year inside the outline (the grown outline where the satellite check
        saved one, else the footprint outline). Loss is any stand-replacing disturbance: mining, plantation clearing, fire and
        logging all count, so the figure is set beside the mine's opened land, not read as deforestation by the company. Crowded
        sites carry neighbours' land, as in the satellite check.
Output  lib/forest_loss.json

  python3 -I pipeline/forest_loss.py
"""
import json, math
from pathlib import Path

import numpy as np

BASE = "https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/Hansen_GFC-2025-v1.13_{layer}_{tile}.tif"
AOI = Path("taxonomy/climate-emissions/satellite/aoi.geojson")
OUT = Path("lib/forest_loss.json")
TREE = 30
CREDIT = "Source: Hansen/UMD/Google/USGS/NASA (Global Forest Change v1.13, CC BY 4.0)"


def tile_of(lon, lat):
    """Granule named by its top-left corner on a 10 degree grid, e.g. 00N_110E covers 0 to 10S, 110E to 120E."""
    top = math.ceil(lat / 10) * 10; left = math.floor(lon / 10) * 10
    ns = f"{abs(top):02d}{'N' if top >= 0 else 'S'}"; ew = f"{abs(left):03d}{'E' if left >= 0 else 'W'}"
    return f"{ns}_{ew}"


def loss_by_year(tc, ly, inside, cell_ha):
    """Pure numpy: hectares of tree cover (>= TREE in 2000) lost per year inside the mask."""
    forest = inside & (tc >= TREE)
    out = {}
    for v in range(1, 26):
        n = int((forest & (ly == v)).sum())
        if n: out[str(2000 + v)] = round(n * cell_ha, 1)
    return out, round(float(forest.sum() * cell_ha), 1)


def main():
    import rasterio, rasterio.features
    from rasterio.windows import from_bounds
    from shapely.geometry import shape, box
    feats = json.loads(AOI.read_text())["features"]
    res = {"credit": CREDIT, "treeCoverThreshold": TREE, "sites": {}}
    for f in feats:
        p = f["properties"]; site = p["site"]
        geom = shape(f["geometry"])
        w, s, e, n = geom.bounds
        tiles = {tile_of(x, y) for x in (w, e) for y in (s, n)}
        per_year, forest2000 = {}, 0.0
        for t in sorted(tiles):
            tb = box(int(t[4:7]) * (1 if t[7] == "E" else -1), (int(t[:2]) * (1 if t[2] == "N" else -1)) - 10,
                     int(t[4:7]) * (1 if t[7] == "E" else -1) + 10, int(t[:2]) * (1 if t[2] == "N" else -1))
            part = geom.intersection(tb)
            if part.is_empty: continue
            with rasterio.open("/vsicurl/" + BASE.format(layer="treecover2000", tile=t)) as tcs, rasterio.open("/vsicurl/" + BASE.format(layer="lossyear", tile=t)) as lys:
                win = from_bounds(*part.bounds, transform=tcs.transform).round_offsets().round_lengths()
                tc = tcs.read(1, window=win); ly = lys.read(1, window=win)
                tr = tcs.window_transform(win)
                inside = rasterio.features.geometry_mask([part], out_shape=tc.shape, transform=tr, invert=True)
            lat = (part.bounds[1] + part.bounds[3]) / 2
            cell_ha = abs(tr.a) * 111320 * math.cos(math.radians(lat)) * abs(tr.e) * 110574 / 1e4
            yrs, f2000 = loss_by_year(tc, ly, inside, cell_ha)
            forest2000 += f2000
            for y, v in yrs.items(): per_year[y] = round(per_year.get(y, 0) + v, 1)
        recent = round(sum(v for y, v in per_year.items() if int(y) >= 2021), 1)
        res["sites"][site] = {"ticker": p["ticker"], "mines": [m["name"] for m in p["mines"]], "forest2000Ha": round(forest2000),
                              "lossHa": dict(sorted(per_year.items())), "loss2021to2025Ha": recent}
        print(f"{p['ticker']} {site}: tree cover 2000 {forest2000:,.0f} ha; lost 2021-2025 {recent:,.0f} ha", flush=True)
    OUT.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
