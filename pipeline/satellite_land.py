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
Growth   Footprint polygons date from about 2019, so pits that grew since can run past the outline. Within the site's growth limit
         (its Voronoi cell, up to 4 km beyond the polygons' reach), ground bare in at least two dry seasons is added when it connects to
         the outline, after an opening that cuts features narrower than about 100 m (haul roads), so roads do not drag in villages or
         plantation blocks; oil palm is never added. Figures are measured on the grown outline.
Split    Ground two watched sites both claim goes to the nearer site's GEM point, so no hectare counts for two companies. No guess is
         made about unwatched neighbours' ground (point splits by distance or by GEM mine size were tested and do not hold up). Instead
         each site gets a crowding share: the part of its outline nearer some other operating GEM mine than its own. Figures are set
         beside a company's report only where its isolated sites (crowding under CROWDED) carry nearly all its GEM output.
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
MIN_CLEAR, TOP_RGB, GROW_YEARS, OPEN_IT = 0.20, 6, 2, 2
CROWDED = 0.25   # crowding share at or above which a site is treated as in a crowded district
ALL_MINES = Path("taxonomy/climate-emissions/satellite/gem_mines_idn.csv")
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


def to_png(rgb, outline, path, overlay=None, ref=None):
    """ref: cells to set the brightness scale from (e.g. cloud-free cells), so bright clouds do not darken the picture."""
    from PIL import Image
    v = np.nan_to_num(rgb.astype(float))
    pool = v[(ref[..., None] & (v > 0))] if ref is not None and ref.any() else v[v > 0]
    lo, hi = np.nanpercentile(pool, [2, 98]) if pool.size else (0, 1)
    img = np.clip((v - lo) / max(hi - lo, 1e-6) * 255, 0, 255).astype(np.uint8)
    if overlay is not None:
        for mask, col in overlay:
            img[mask] = (0.45 * img[mask] + 0.55 * np.array(col)).astype(np.uint8)
    img[outline] = (255, 255, 255)
    im = Image.fromarray(img)
    if max(im.size) > 1200: im.thumbnail((1200, 1200))
    path.parent.mkdir(parents=True, exist_ok=True); im.save(path, optimize=True)


def nearest_mask(p, epsg, geobox, competitors):
    """Cells nearer this site's GEM point than to any competitor point (plain distance). Mines sharing a point act as one."""
    import math
    from pyproj import Transformer
    tf = Transformer.from_crs(4326, epsg, always_xy=True)
    h, w = geobox.shape; tr = geobox.affine
    xs = tr.c + tr.a * (np.arange(w) + 0.5); ys = tr.f + tr.e * (np.arange(h) + 0.5)
    X, Y = np.meshgrid(xs, ys)
    sx, sy = tf.transform(p["lon"], p["lat"])
    mine_d = np.hypot(X - sx, Y - sy).astype(np.float32)
    best = np.full((h, w), np.inf, np.float32)
    cx, cy = (xs[0] + xs[-1]) / 2, (ys[0] + ys[-1]) / 2; reach = max(xs[-1] - xs[0], ys[0] - ys[-1]) + 30000
    for lon, lat in competitors:
        x, y = tf.transform(lon, lat)
        if math.hypot(x - sx, y - sy) < 200 or math.hypot(x - cx, y - cy) > reach: continue   # same place as this site, or too far
        best = np.minimum(best, np.hypot(X - x, Y - y).astype(np.float32))
    return mine_d <= best


def watched_points(site):
    """GEM points of every other watched site (all companies): ground is split among these so no hectare counts twice."""
    feats = json.loads(AOI.read_text())["features"]
    return [(f["properties"]["lon"], f["properties"]["lat"]) for f in feats if f["properties"]["site"] != site and "lat" in f["properties"]]


def all_mine_points():
    """Every operating Indonesian coal mine GEM lists, tracked or not: used only to say how crowded a site is."""
    import csv
    return [(float(r["lon"]), float(r["lat"])) for r in csv.DictReader(ALL_MINES.open()) if r["status"] == "Operating"]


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


def latest_picture(cat, geom, epsg, site, days=150, want=0.85, inside_override=None):
    """Most recent pass in the last `days` that sees at least `want` of the outline clear (judged on the scene classification
    inside the outline, not the tile's cloud cover), else the clearest one found. Reads SCL first, colour for one pass only."""
    import odc.stac
    today = date.today(); bbox = geom.bounds
    if inside_override is not None: inside, outline, gb0 = inside_override; bbox = None
    items = list(cat.search(collections=["sentinel-2-l2a"], bbox=bbox or gb0.extent.to_crs(4326).boundingbox, datetime=f"{date.fromordinal(today.toordinal() - days)}/{today}",
                            query={"eo:cloud_cover": {"lt": 70}}, max_items=40).items())
    if not items: return None
    if inside_override is not None:
        ds = odc.stac.load(items, bands=["B04", "B03", "B02", "SCL"], geobox=gb0, groupby="solar_day", chunks={"x": 2048, "y": 2048})
    else:
        ds = odc.stac.load(items, bands=["B04", "B03", "B02", "SCL"], bbox=bbox, crs=f"EPSG:{epsg}", resolution=RES, groupby="solar_day",
                           chunks={"x": 2048, "y": 2048})
        inside, outline = grid_masks(geom, epsg, ds.odc.geobox)
    scl = ds.SCL.values
    clear = [float((np.isin(scl[i], CLEAR) & inside).sum() / max(inside.sum(), 1)) for i in range(scl.shape[0])]
    order = sorted(range(len(clear)), key=lambda i: ds.time.values[i], reverse=True)
    pick = next((i for i in order if clear[i] >= want), max(range(len(clear)), key=clear.__getitem__))
    one = ds.isel(time=pick)
    rgb = np.dstack([one.B04.values, one.B03.values, one.B02.values]).astype("float32")
    cf = CACHE / site / "crop.json"
    cj = json.loads(cf.read_text()) if cf.exists() else None
    sl = (slice(*cj["r"]), slice(*cj["c"])) if cj and cj.get("shape") == [int(x) for x in inside.shape] else crop_of(inside)
    clear_px = np.isin(scl[pick], CLEAR)
    to_png(rgb[sl], outline[sl], PNG / f"{site}_latest.png", ref=clear_px[sl])
    return {"date": str(ds.time.values[pick])[:10], "clear": round(clear[pick], 2)}


def grow(core, raw_years, palm, limit):
    """Add bare ground connected to the outline: bare in GROW_YEARS or more seasons, opened to drop thin features, within the limit."""
    from scipy import ndimage
    bare_n = sum((c == 1).astype(np.int16) for c in raw_years)
    cand = (bare_n >= GROW_YEARS) & limit & ~core
    if palm is not None: cand &= ~palm
    cand = ndimage.binary_opening(cand, structure=np.ones((3, 3)), iterations=OPEN_IT)
    lab, n = ndimage.label(cand, structure=np.ones((3, 3)))
    if not n: return core, 0
    touch = np.unique(lab[ndimage.binary_dilation(core, iterations=3) & (lab > 0)])
    add = np.isin(lab, touch[touch > 0])
    return core | add, int(add.sum())


def crop_of(mask, margin=0.08):
    """Slices framing the outline with a small margin, so pictures show the mine rather than the whole growth box."""
    r, c = np.where(mask)
    if not len(r): return (slice(None), slice(None))
    h, w = mask.shape; mr, mc = int((r.max() - r.min()) * margin) + 5, int((c.max() - c.min()) * margin) + 5
    return (slice(max(r.min() - mr, 0), min(r.max() + mr + 1, h)), slice(max(c.min() - mc, 0), min(c.max() + mc + 1, w)))


def edge(mask):
    from scipy import ndimage
    return mask & ~ndimage.binary_erosion(mask, iterations=2)


def measure(cat, f, years):
    import odc.stac
    from shapely.geometry import shape
    p = f["properties"]; geom = shape(f["geometry"]); site = p["site"]; epsg = p["epsg"]
    lim_geom = shape(p["limit"]) if p.get("limit") else geom
    bbox = lim_geom.bounds
    first = next(iter(cat.search(collections=["sentinel-2-l2a"], bbox=bbox, datetime=f"{years[-1]}-06-01/{years[-1]}-10-31", max_items=1).items()))
    gb = odc.stac.load([first], bands=["SCL"], bbox=bbox, crs=f"EPSG:{epsg}", resolution=RES, chunks={}).odc.geobox
    core0, _ = grid_masks(geom, epsg, gb)
    limit0, _ = grid_masks(lim_geom, epsg, gb)
    own = nearest_mask(p, epsg, gb, watched_points(site))
    core, limit = core0 & own, limit0 & own
    shared = round(float((core0 & ~own).sum() * (RES * RES) / 1e4))
    if core.sum() * (RES * RES) / 1e4 < 50:   # under 50 ha left: the ground around it belongs to bigger mines nearby
        print(f"   no ground of its own after the size-weighted split ({shared:,} ha nearer other mines)", flush=True)
        return {"empty": True, "ticker": p["ticker"], "mines": p["mines"], "sharedHa": shared,
                "why": "all mapped mine ground around it is nearer a bigger mine once size is allowed for"}
    palm = palm_mask(site, epsg, gb)
    ha = (RES * RES) / 1e4
    cdir = CACHE / site; cdir.mkdir(parents=True, exist_ok=True)
    meta, raw, rgbs = {}, {}, {}
    for y in years:                                    # 1. classes per season over the whole growth limit (cached)
        c = cdir / f"{y}.npz"
        if c.exists():
            z = np.load(c)
            if tuple(z["shape"]) == limit.shape: raw[y] = z["cls"]; meta[y] = json.loads(str(z["meta"])); print(f"   {y}: cached", flush=True); continue
        got = load_season(cat, bbox, epsg, limit if limit.any() else limit0, y)
        if not got or "cls" not in got: meta[y] = {"scenes": (got or {}).get("scenes", 0)}; print(f"   {y}: nothing usable", flush=True); continue
        raw[y] = got["cls"]; meta[y] = {"scenes": got["scenes"], "used": got["used"]}; rgbs[y] = got["rgb"]
        np.savez_compressed(c, cls=raw[y], shape=np.array(limit.shape), meta=json.dumps(meta[y]))
        print(f"   {y}: {got['used']} of {got['scenes']} passes used", flush=True)
    inside, added = grow(core, list(raw.values()), palm, limit)   # 2. outline grown with the pit
    outline = edge(inside)
    cf = cdir / "crop.json"   # fixed per outline, so pictures of cached years stay aligned with new ones
    cj = json.loads(cf.read_text()) if cf.exists() else None
    if not cj or cj.get("shape") != [int(x) for x in inside.shape]:
        sl = crop_of(inside); cj = {"shape": [int(x) for x in inside.shape], "r": [int(sl[0].start), int(sl[0].stop)], "c": [int(sl[1].start), int(sl[1].stop)]}
        cf.write_text(json.dumps(cj))
        missing = [y for y in raw if y not in rgbs]
        if missing: print(f"   crop changed: pictures for cached years {missing} are redrawn", flush=True)
        for y in missing:
            got = load_season(cat, bbox, epsg, limit, y)
            if got and "rgb" in got: rgbs[y] = got["rgb"]
    sl = (slice(*cj["r"]), slice(*cj["c"]))
    np.savez_compressed(cdir / "inside.npz", inside=inside, shape=np.array(inside.shape))
    for y, rgb in rgbs.items(): to_png(rgb[sl], outline[sl], PNG / f"{site}_{y}.png")
    yrs, carry, prev = {}, None, None                   # 3. figures on the grown outline
    for y in years:
        yrs[y] = dict(meta.get(y, {"scenes": 0}))
        if y not in raw: continue
        seen = raw[y] > 0
        cls = np.where(seen, raw[y], carry) if carry is not None else raw[y]
        yrs[y].update({"bareHa": round(float(((cls == 1) & inside).sum() * ha)), "vegetatedHa": round(float(((cls == 2) & inside).sum() * ha)),
                       "clearShare": round(float((seen & inside).sum() / max(inside.sum(), 1)), 2)})
        if prev is not None: yrs[y].update(transitions(prev, cls, inside, palm))
        prev = carry = cls; raw[y] = cls
    done = [y for y in years if y in raw]
    change = None
    if len(done) >= 2 and (PNG / f"{site}_{done[-1]}.png").exists():
        a, b = raw[done[0]], raw[done[-1]]; both = inside & (a > 0) & (b > 0)
        green = both & (a == 1) & (b == 2)
        if palm is not None: green &= ~palm
        overlay_png(PNG / f"{site}_{done[-1]}.png", [((both & (a == 2) & (b == 1))[sl], (230, 60, 50)), (green[sl], (60, 200, 90))], PNG / f"{site}_change.png")
        change = f"{site}_change.png"
    area = round(float(inside.sum() * ha)); grown = round(added * ha)
    near_all = nearest_mask(p, epsg, gb, all_mine_points())
    crowded = round(float((inside & ~near_all).sum() / max(inside.sum(), 1)), 2)   # share nearer some other mine: a label, not a cut
    how = p["how"] + (f"; {shared:,} ha of it nearer another watched mine left to that mine" if shared else "") + (f"; grown by {grown:,} ha of connected bare ground the polygons missed" if grown else "")
    out = {"ticker": p["ticker"], "mines": p["mines"], "areaHa": area, "outline": how, "fallback": p["fallback"], "grownHa": grown,
           "sharedHa": shared, "crowded": crowded, "split": "nearest watched site",
           "masked": palm is not None, "palmHa": round(float((palm & inside).sum() * ha)) if palm is not None else None,
           "years": {str(k): v for k, v in yrs.items()}, "reading": reading(site, yrs, None),
           "images": {"years": done, "change": change}, "latest": latest_picture(cat, geom, epsg, site, inside_override=(inside, outline, gb))}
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
        p = f["properties"]; ov = None; z = CACHE / a.site / "inside.npz"
        if z.exists() and p.get("limit"):
            lim = shape(p["limit"])
            first = next(iter(cat.search(collections=["sentinel-2-l2a"], bbox=lim.bounds, max_items=1).items()))
            gb = odc.stac.load([first], bands=["SCL"], bbox=lim.bounds, crs=f"EPSG:{p['epsg']}", resolution=RES, chunks={}).odc.geobox
            ins = np.load(z)["inside"]
            if ins.shape == gb.shape: ov = (ins, edge(ins), gb)
        res = {"latest": latest_picture(cat, shape(f["geometry"]), p["epsg"], a.site, inside_override=ov)}
    else:
        print(f"== {f['properties']['ticker']} {a.site} ({f['properties']['areaHa']:,} ha)", flush=True)
        res = measure(cat, f, list(range(y0, y1 + 1)))
        print("   " + res.get("reading", res.get("why", "")), flush=True)
    (Path(a.out) / f"{a.site}.json").write_text(json.dumps({a.site: res}))


if __name__ == "__main__":
    main()
