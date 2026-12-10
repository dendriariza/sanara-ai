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
Oil palm Plantation replanting also reads as bare then vegetated. Cells inside the oil-palm extent (Descals et al. 2024, as of
         2021; cut per outline by satellite_aoi.py) are left out of newly green only. Newly bare keeps them, because mines also expand
         into former plantations and that opening must still count. Sites measured before the mask existed carry masked: false.
Speed    Only the scene classification is read first; passes that see less than MIN_CLEAR of the outline are dropped before any band
         is read. Red and near-infrared come from the kept passes; blue and green only from the clearest TOP_RGB. Each year's classes
         are cached per site, so a rerun or a new dry season reads only the years not cached.
Output   One site per call: <out>/<site>.json, public/satellite/<site>_*.png, cache/<site>/<year>.npz. satellite_merge.py joins
         the sites into lib/satellite.json.

  python3 -I pipeline/satellite_land.py --site M0678 --years 2019-2025 --out out/
  python3 -I pipeline/satellite_land.py --site M0678 --latest-only --out out/
"""
import argparse, io, json, sys
from datetime import date
from pathlib import Path

import numpy as np

AOI = Path("taxonomy/climate-emissions/satellite/aoi.geojson")
OUT = Path("lib/satellite.json"); PNG = Path("public/satellite")
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
BARE, VEG, MIN_OBS, RES = 0.30, 0.50, 2, 20
MIN_CLEAR, TOP_RGB = 0.20, 6
CACHE, PALM = Path("taxonomy/climate-emissions/satellite/cache"), Path("taxonomy/climate-emissions/satellite/oilpalm")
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


def transitions(prev, cur, inside, palm=None):
    both = inside & (prev > 0) & (cur > 0) & (prev != 3) & (cur != 3)
    ha = (RES * RES) / 1e4
    green = both & (prev == 1) & (cur == 2)
    out = {"newlyBareHa": round(float((both & (prev == 2) & (cur == 1)).sum() * ha)), "comparedHa": round(float(both.sum() * ha))}
    if palm is not None:
        out["palmGreenHa"] = round(float((green & palm).sum() * ha)); green = green & ~palm
    out["newlyGreenHa"] = round(float(green.sum() * ha))
    return out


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


def grid_masks(geom, epsg, geobox):
    import rasterio.features, geopandas as gpd
    g = gpd.GeoSeries([geom], crs=4326).to_crs(epsg).iloc[0]; tr = geobox.affine; shp = geobox.shape
    inside = rasterio.features.geometry_mask([g], out_shape=shp, transform=tr, invert=True)
    outline = inside & ~rasterio.features.geometry_mask([g.buffer(-2 * RES)], out_shape=shp, transform=tr, invert=True)
    return inside, outline


def palm_mask(site, epsg, geobox):
    """Oil-palm extent on the measurement grid (True = plantation as of 2021), or None if the site has no cut."""
    f = PALM / f"{site}.tif"
    if not f.exists(): return None
    import rasterio
    from rasterio.warp import reproject, Resampling
    dst = np.zeros(geobox.shape, np.uint8)
    with rasterio.open(f) as src:
        reproject(rasterio.band(src, 1), dst, dst_transform=geobox.affine, dst_crs=f"EPSG:{epsg}", resampling=Resampling.mode)
    return dst > 0


def load_season(cat, bbox, epsg, inside, y):
    """Dry-season composite for one year, reading the scene classification first and bands only for passes worth reading."""
    import odc.stac
    items = list(cat.search(collections=["sentinel-2-l2a"], bbox=bbox, datetime=f"{y}-06-01/{y}-10-31",
                            query={"eo:cloud_cover": {"lt": 80}}, max_items=80).items())
    if not items: return None
    ds = odc.stac.load(items, bands=["B04", "B03", "B02", "B08", "SCL"], bbox=bbox, crs=f"EPSG:{epsg}", resolution=RES,
                       groupby="solar_day", chunks={"x": 2048, "y": 2048})
    scl = ds.SCL.values                                           # only SCL is read here
    if scl.shape[1:] != inside.shape: raise ValueError(f"grid changed: {scl.shape[1:]} vs {inside.shape}")
    frac = np.array([(np.isin(scl[i], CLEAR) & inside).sum() / max(inside.sum(), 1) for i in range(scl.shape[0])])
    keep = [i for i in range(len(frac)) if frac[i] >= MIN_CLEAR]
    if not keep: return {"scenes": len(items), "used": 0}
    sub = ds.isel(time=keep)
    red, nir = sub.B04.values.astype("float32"), sub.B08.values.astype("float32")
    cls, med, n = classify(red, nir, scl[keep])
    top = sorted(range(len(keep)), key=lambda j: -frac[keep[j]])[:TOP_RGB]
    ok = np.isin(scl[keep][top], CLEAR)
    def comp(v):
        v = v.astype("float32"); v[~ok] = np.nan
        with np.errstate(all="ignore"): return np.nanmedian(v, 0)
    rgb = np.dstack([comp(red[top]), comp(sub.B03.isel(time=top).values), comp(sub.B02.isel(time=top).values)])
    return {"scenes": len(items), "used": len(keep), "cls": cls, "rgb": rgb}


def overlay_png(base, masks, path):
    """Change map drawn on an existing yearly picture (masks resized to the picture)."""
    from PIL import Image
    im = np.array(Image.open(base).convert("RGB")); h, w = im.shape[:2]
    for m, col in masks:
        mm = np.array(Image.fromarray(m.astype(np.uint8) * 255).resize((w, h), Image.NEAREST)) > 0
        im[mm] = (0.45 * im[mm] + 0.55 * np.array(col)).astype(np.uint8)
    Image.fromarray(im).save(path, optimize=True)


def latest_picture(cat, geom, epsg, site, days=150, want=0.85):
    """Most recent pass in the last `days` that sees at least `want` of the outline clear (judged on the scene classification
    inside the outline, not the tile's cloud cover), else the clearest one found. Reads SCL first, colour for one pass only."""
    import odc.stac
    today = date.today(); bbox = geom.bounds
    items = list(cat.search(collections=["sentinel-2-l2a"], bbox=bbox, datetime=f"{date.fromordinal(today.toordinal() - days)}/{today}",
                            query={"eo:cloud_cover": {"lt": 70}}, max_items=40).items())
    if not items: return None
    ds = odc.stac.load(items, bands=["B04", "B03", "B02", "SCL"], bbox=bbox, crs=f"EPSG:{epsg}", resolution=RES, groupby="solar_day",
                       chunks={"x": 2048, "y": 2048})
    inside, outline = grid_masks(geom, epsg, ds.odc.geobox)
    scl = ds.SCL.values
    clear = [float((np.isin(scl[i], CLEAR) & inside).sum() / max(inside.sum(), 1)) for i in range(scl.shape[0])]
    order = sorted(range(len(clear)), key=lambda i: ds.time.values[i], reverse=True)
    pick = next((i for i in order if clear[i] >= want), max(range(len(clear)), key=clear.__getitem__))
    one = ds.isel(time=pick)
    rgb = np.dstack([one.B04.values, one.B03.values, one.B02.values]).astype("float32")
    to_png(rgb, outline, PNG / f"{site}_latest.png")
    return {"date": str(ds.time.values[pick])[:10], "clear": round(clear[pick], 2)}


def measure(cat, f, years):
    import odc.stac
    from shapely.geometry import shape
    p = f["properties"]; geom = shape(f["geometry"]); site = p["site"]; epsg = p["epsg"]; bbox = geom.bounds
    gb = None
    # the grid: same bbox, crs and resolution every year, so take it from a one-item load
    first = next(iter(cat.search(collections=["sentinel-2-l2a"], bbox=bbox, datetime=f"{years[-1]}-06-01/{years[-1]}-10-31", max_items=1).items()))
    gb = odc.stac.load([first], bands=["SCL"], bbox=bbox, crs=f"EPSG:{epsg}", resolution=RES, chunks={}).odc.geobox
    inside, outline = grid_masks(geom, epsg, gb)
    palm = palm_mask(site, epsg, gb)
    ha = (RES * RES) / 1e4
    cdir = CACHE / site; cdir.mkdir(parents=True, exist_ok=True)
    yrs, raw, carry, prev = {}, {}, None, None
    for y in years:
        c = cdir / f"{y}.npz"; got = None
        if c.exists():
            z = np.load(c)
            if tuple(z["shape"]) == inside.shape: raw[y] = z["cls"]; yrs[y] = json.loads(str(z["meta"])); print(f"   {y}: cached", flush=True)
        if y not in raw:
            got = load_season(cat, bbox, epsg, inside, y)
            if not got or "cls" not in got: yrs[y] = {"scenes": (got or {}).get("scenes", 0)}; print(f"   {y}: nothing usable", flush=True); continue
            raw[y] = got["cls"]; yrs[y] = {"scenes": got["scenes"], "used": got["used"]}
            to_png(got["rgb"], outline, PNG / f"{site}_{y}.png")
            np.savez_compressed(c, cls=raw[y], shape=np.array(inside.shape), meta=json.dumps(yrs[y]))
        seen = raw[y] > 0
        cls = np.where(seen, raw[y], carry) if carry is not None else raw[y]
        yrs[y].update({"bareHa": round(float(((cls == 1) & inside).sum() * ha)), "vegetatedHa": round(float(((cls == 2) & inside).sum() * ha)),
                       "clearShare": round(float((seen & inside).sum() / max(inside.sum(), 1)), 2)})
        if prev is not None: yrs[y].update(transitions(prev, cls, inside, palm))
        print(f"   {y}: bare {yrs[y]['bareHa']:,} ha, clear {yrs[y]['clearShare']:.0%}" + (f", newly bare {yrs[y]['newlyBareHa']:,}, newly green {yrs[y]['newlyGreenHa']:,}" if prev is not None else ""), flush=True)
        prev = carry = cls
        raw[y] = cls     # keep the carried class for the change map
    done = [y for y in years if y in raw]
    change = None
    if len(done) >= 2 and (PNG / f"{site}_{done[-1]}.png").exists():
        a, b = raw[done[0]], raw[done[-1]]; both = inside & (a > 0) & (b > 0)
        green = both & (a == 1) & (b == 2)
        if palm is not None: green &= ~palm
        overlay_png(PNG / f"{site}_{done[-1]}.png", [(both & (a == 2) & (b == 1), (230, 60, 50)), (green, (60, 200, 90))], PNG / f"{site}_change.png")
        change = f"{site}_change.png"
    out = {"ticker": p["ticker"], "mines": p["mines"], "areaHa": p["areaHa"], "outline": p["how"], "fallback": p["fallback"],
           "masked": palm is not None, "palmHa": round(float((palm & inside).sum() * ha)) if palm is not None else None,
           "years": {str(k): v for k, v in yrs.items()}, "reading": reading(site, yrs, None),
           "images": {"years": done, "change": change}, "latest": latest_picture(cat, geom, epsg, site)}
    if palm is not None and out["palmHa"]:
        pg = sum(v.get("palmGreenHa") or 0 for v in yrs.values())
        out["reading"] += f" About {out['palmHa']:,} ha inside the outline is oil palm (2021 map); {pg:,} ha of greening there is left out as plantation replanting."
    return out


def main():
    import planetary_computer, pystac_client, odc.stac, dask
    odc.stac.configure_rio(cloud_defaults=True); dask.config.set(scheduler="threads", num_workers=16)
    ap = argparse.ArgumentParser(); ap.add_argument("--site", required=True); ap.add_argument("--years", default="2019-2025")
    ap.add_argument("--latest-only", action="store_true"); ap.add_argument("--out", default="out")
    a = ap.parse_args()
    y0, y1 = map(int, a.years.split("-"))
    cat = pystac_client.Client.open(STAC, modifier=planetary_computer.sign_inplace)
    f = next(x for x in json.loads(AOI.read_text())["features"] if x["properties"]["site"] == a.site)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    if a.latest_only:
        from shapely.geometry import shape
        res = {"latest": latest_picture(cat, shape(f["geometry"]), f["properties"]["epsg"], a.site)}
    else:
        print(f"== {f['properties']['ticker']} {a.site} ({f['properties']['areaHa']:,} ha)", flush=True)
        res = measure(cat, f, list(range(y0, y1 + 1)))
        print("   " + res["reading"], flush=True)
    (Path(a.out) / f"{a.site}.json").write_text(json.dumps({a.site: res}))


if __name__ == "__main__":
    main()
