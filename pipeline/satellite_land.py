"""Land opened and land turned green at each mine, measured from Sentinel-2, with pictures. Runs on GitHub Actions.

Imagery  Copernicus Sentinel-2 surface reflectance (level 2A) through Microsoft Planetary Computer; no account needed.
         Credit on every picture and figure: "Contains modified Copernicus Sentinel data".
Season   One composite per year from the dry season, June to October, when Kalimantan and Sumatra are least cloudy.
Method   Inside each outline (pipeline/satellite_aoi.py), every 20 m cell is classed per year from the median of its cloud-free
         observations (scene classification masks cloud, shadow and cirrus; a cell needs MIN_OBS clear looks):
           bare        NDVI < BARE  and not water        pits, dumps, roads, freshly cleared land
           vegetated   NDVI >= VEG                       forest, plantation, and reclamation once plants have grown
         cells in between are left unclassed. A cell hidden by cloud all season keeps the class it last showed (carried forward),
         so cloudy years do not hide change; its first clear year after the gap takes the change. Year on year:
           newly bare  vegetated last year, bare this year   -> compared with the land a company says it opened
           newly green bare last year, vegetated this year   -> compared with the land a company says it reclaimed
         Replanted land takes one to three years to read as vegetated, so the satellite lags the reports.
Output   lib/satellite.json (figures and a written reading per site) and public/satellite/*.png (true colour per year, a change map).

  python3 -I pipeline/satellite_land.py --years 2019-2025
"""
import argparse, io, json, sys
from datetime import date
from pathlib import Path

import numpy as np

AOI = Path("taxonomy/climate-emissions/satellite/aoi.geojson")
OUT = Path("lib/satellite.json"); PNG = Path("public/satellite")
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
BARE, VEG, MIN_OBS, RES = 0.30, 0.50, 2, 20
CLEAR = [2, 4, 5, 6, 7]           # scene classes kept: dark area (exposed coal, wet pits), vegetation, bare soil, water, unclassified; cloud, shadow, cirrus dropped
CREDIT = "Contains modified Copernicus Sentinel data"


def classify(red, nir, scl):
    """Per-year composite and class from a stack of scenes (time, y, x). Pure numpy, testable without the network."""
    ok = np.isin(scl, CLEAR) & (red > 0) & (nir > 0)
    n = ok.sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        ndvi = np.where(ok, (nir - red) / (nir + red), np.nan)
        med = np.nanmedian(ndvi, 0)
        water = np.nanmedian(np.where(ok, (scl == 6).astype(float), np.nan), 0) > 0.5
    cls = np.zeros(med.shape, np.int8)                      # 0 unclassed, 1 bare, 2 vegetated, 3 water
    valid = n >= MIN_OBS
    cls[valid & (med < BARE)] = 1
    cls[valid & (med >= VEG)] = 2
    cls[valid & water] = 3
    return cls, med, n


def transitions(prev, cur, inside):
    both = inside & (prev > 0) & (cur > 0) & (prev != 3) & (cur != 3)
    ha = (RES * RES) / 1e4
    return {"newlyBareHa": round(float((both & (prev == 2) & (cur == 1)).sum() * ha)),
            "newlyGreenHa": round(float((both & (prev == 1) & (cur == 2)).sum() * ha)),
            "comparedHa": round(float(both.sum() * ha))}


def reading(site, yrs, latest):
    """A short written analysis of what the pictures and figures show for one site."""
    ys = [y for y in sorted(yrs) if yrs[y].get("bareHa") is not None]
    if len(ys) < 2: return "Too few clear dry-season composites to measure change."
    a, b = ys[0], ys[-1]
    ba, bb = yrs[a]["bareHa"], yrs[b]["bareHa"]
    nb = sum(yrs[y].get("newlyBareHa") or 0 for y in ys[1:]); ng = sum(yrs[y].get("newlyGreenHa") or 0 for y in ys[1:])
    trend = "grew" if bb > ba * 1.05 else "shrank" if bb < ba * 0.95 else "stayed about the same"
    txt = (f"Bare ground inside the outline {trend}, from {ba:,} ha in {a} to {bb:,} ha in {b}. Over {a}–{b}, about {nb:,} ha turned from "
           f"vegetated to bare and about {ng:,} ha from bare to vegetated, so roughly {ng / nb:.2f} ha greened for every hectare opened. " if nb else
           f"Bare ground inside the outline {trend}, from {ba:,} ha in {a} to {bb:,} ha in {b}. ")
    last = yrs[b]
    if last.get("newlyBareHa") is not None:
        txt += f"In {b} alone: {last['newlyBareHa']:,} ha newly bare, {last['newlyGreenHa']:,} ha newly vegetated. "
    low = [y for y in ys if yrs[y]["clearShare"] < 0.6]
    if low: txt += f"Cloud hid more than 40% of the area all season in {', '.join(map(str, low))}; hidden cells keep their last clear reading, so change there shows up a year late. "
    return txt.strip()


def to_png(rgb, outline, path, overlay=None):
    from PIL import Image
    v = np.nan_to_num(rgb.astype(float))
    lo, hi = np.nanpercentile(v[v > 0], [2, 98]) if (v > 0).any() else (0, 1)
    img = np.clip((v - lo) / max(hi - lo, 1e-6) * 255, 0, 255).astype(np.uint8)
    if overlay is not None:
        for mask, col in overlay:
            img[mask] = (0.45 * img[mask] + 0.55 * np.array(col)).astype(np.uint8)
    img[outline] = (255, 255, 255)
    im = Image.fromarray(img)
    if max(im.size) > 1200: im.thumbnail((1200, 1200))
    path.parent.mkdir(parents=True, exist_ok=True); im.save(path, optimize=True)


def latest_picture(cat, geom, epsg, site, days=150, want=0.85):
    """Most recent pass in the last `days` that sees at least `want` of the outline clear (judged on the scene classification
    inside the outline, not the tile's cloud cover), else the clearest one found. Writes {site}_latest.png; returns its date."""
    import odc.stac, rasterio.features, geopandas as gpd
    today = date.today(); bbox = geom.bounds
    items = sorted(cat.search(collections=["sentinel-2-l2a"], bbox=bbox, datetime=f"{date.fromordinal(today.toordinal() - days)}/{today}",
                              query={"eo:cloud_cover": {"lt": 70}}, max_items=40).items(), key=lambda i: i.datetime, reverse=True)
    if not items: return None
    ds = odc.stac.load(items, bands=["B04", "B03", "B02", "SCL"], bbox=bbox, crs=f"EPSG:{epsg}", resolution=RES, groupby="solar_day").compute()
    g = gpd.GeoSeries([geom], crs=4326).to_crs(epsg).iloc[0]; tr = ds.odc.geobox.affine; shp = ds.SCL.shape[1:]
    inside = rasterio.features.geometry_mask([g], out_shape=shp, transform=tr, invert=True)
    outline = inside & ~rasterio.features.geometry_mask([g.buffer(-2 * RES)], out_shape=shp, transform=tr, invert=True)
    clear = [float((np.isin(ds.SCL.values[i], CLEAR) & inside).sum() / max(inside.sum(), 1)) for i in range(ds.sizes["time"])]
    order = sorted(range(len(clear)), key=lambda i: ds.time.values[i], reverse=True)
    pick = next((i for i in order if clear[i] >= want), max(range(len(clear)), key=clear.__getitem__))
    rgb = np.dstack([ds.B04.values[pick], ds.B03.values[pick], ds.B02.values[pick]]).astype("float32")
    to_png(rgb, outline, PNG / f"{site}_latest.png")
    return {"date": str(ds.time.values[pick])[:10], "clear": round(clear[pick], 2)}


def main():
    import planetary_computer, pystac_client, odc.stac, rasterio.features
    from shapely.geometry import shape
    import geopandas as gpd
    ap = argparse.ArgumentParser(); ap.add_argument("--years", default="2019-2025"); ap.add_argument("--sites", default=""); ap.add_argument("--latest-only", action="store_true")
    a = ap.parse_args()
    y0, y1 = map(int, a.years.split("-")); years = list(range(y0, y1 + 1))
    cat = pystac_client.Client.open(STAC, modifier=planetary_computer.sign_inplace)
    feats = json.loads(AOI.read_text())["features"]
    if a.sites: feats = [f for f in feats if f["properties"]["site"] in a.sites.split(",")]
    out = json.loads(OUT.read_text()) if OUT.exists() else {"credit": CREDIT, "method": {}, "sites": {}}
    out["method"] = {"res": RES, "bare": BARE, "veg": VEG, "minObs": MIN_OBS, "season": "June to October", "imagery": "Sentinel-2 L2A, Microsoft Planetary Computer"}
    for f in feats:
        p = f["properties"]; geom = shape(f["geometry"]); site = p["site"]; epsg = p["epsg"]
        if a.latest_only:   # monthly: refresh the latest picture only; the yearly figures change once a dry season is complete
            if site in out["sites"]:
                out["sites"][site]["latest"] = latest_picture(cat, geom, epsg, site); OUT.write_text(json.dumps(out, indent=1))
                print(f"   {site}: latest {out['sites'][site]['latest']}", flush=True)
            continue
        bbox = geom.bounds
        print(f"== {p['ticker']} {site} ({p['areaHa']:,} ha)", flush=True)
        yrs, cls_by, rgb_by, inside, outline, carry = {}, {}, {}, None, None, None
        for y in years:
            items = list(cat.search(collections=["sentinel-2-l2a"], bbox=bbox, datetime=f"{y}-06-01/{y}-10-31",
                                    query={"eo:cloud_cover": {"lt": 80}}, max_items=80).items())
            if not items: yrs[y] = {"scenes": 0}; print(f"   {y}: no scenes", flush=True); continue
            ds = odc.stac.load(items, bands=["B04", "B03", "B02", "B08", "SCL"], bbox=bbox, crs=f"EPSG:{epsg}", resolution=RES,
                               groupby="solar_day", chunks={"x": 1024, "y": 1024}).compute()
            red, nir, scl = ds.B04.values.astype("float32"), ds.B08.values.astype("float32"), ds.SCL.values
            cls, med, n = classify(red, nir, scl)
            seen = cls > 0
            if carry is not None: cls = np.where(seen, cls, carry)   # cloud-hidden cells keep their last clear class
            carry = cls
            if inside is None:
                g = gpd.GeoSeries([geom], crs=4326).to_crs(epsg).iloc[0]
                tr = ds.odc.geobox.affine
                inside = rasterio.features.geometry_mask([g], out_shape=cls.shape, transform=tr, invert=True)
                outline = inside & ~rasterio.features.geometry_mask([g.buffer(-2 * RES)], out_shape=cls.shape, transform=tr, invert=True)
            ha = (RES * RES) / 1e4
            ok = np.isin(scl, CLEAR)
            def comp(b):
                v = ds[b].values.astype("float32"); v[~ok] = np.nan
                with np.errstate(all="ignore"): return np.nanmedian(v, 0)
            rgb = np.dstack([comp("B04"), comp("B03"), comp("B02")]); rgb_by[y] = rgb
            cls_by[y] = cls
            yrs[y] = {"scenes": len(items), "bareHa": round(float(((cls == 1) & inside).sum() * ha)), "vegetatedHa": round(float(((cls == 2) & inside).sum() * ha)),
                      "clearShare": round(float((seen & inside).sum() / max(inside.sum(), 1)), 2), "classedShare": round(float(((cls > 0) & inside).sum() / max(inside.sum(), 1)), 2)}
            if y - 1 in cls_by: yrs[y].update(transitions(cls_by[y - 1], cls, inside))
            to_png(rgb, outline, PNG / f"{site}_{y}.png")
            print(f"   {y}: {len(items)} scenes, bare {yrs[y]['bareHa']:,} ha, clear {yrs[y]['clearShare']:.0%}", flush=True)
        done = [y for y in years if y in cls_by]
        if len(done) >= 2:   # change map, first to last measured year: red = opened, green = turned green
            first, last = done[0], done[-1]
            both = inside & (cls_by[first] > 0) & (cls_by[last] > 0)
            opened = both & (cls_by[first] == 2) & (cls_by[last] == 1); greened = both & (cls_by[first] == 1) & (cls_by[last] == 2)
            to_png(rgb_by[last], outline, PNG / f"{site}_change.png", overlay=[(opened, (230, 60, 50)), (greened, (60, 200, 90))])
        latest = latest_picture(cat, geom, epsg, site)
        out["sites"][site] = {"ticker": p["ticker"], "mines": p["mines"], "areaHa": p["areaHa"], "outline": p["how"], "fallback": p["fallback"],
                              "years": {str(k): v for k, v in yrs.items()}, "latest": latest, "reading": reading(site, yrs, latest),
                              "images": {"years": [y for y in done], "change": f"{site}_change.png" if len(done) >= 2 else None}}
        print("   " + out["sites"][site]["reading"], flush=True)
        OUT.write_text(json.dumps(out, indent=1))   # save after each site, so a long run keeps what it finished


if __name__ == "__main__":
    main()
