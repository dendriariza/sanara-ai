"""Areas to watch from space: one outline per coal mine, plus the oil-palm map cut to each outline. Runs on GitHub Actions.

Sources Tang, L. and Werner, T.T. (2023), global mining footprint, Communications Earth & Environment 4:134; polygons on Zenodo
        (record 7894216), CC BY 4.0: pits, waste dumps, ponds and plant, drawn from imagery of about 2019.
        Descals, A. et al. (2024), global oil palm extent 2021 (10 m) and planting year, ESSD 16:5111; Zenodo 13379129, CC BY 4.0.
Method  For each operating GEM mine of the companies asked for, keep the footprint polygons whose edge comes within RADIUS_KM of
        the GEM mine point, merge them and widen by BUFFER_KM so that land opened since the polygons were drawn is inside. Mines
        sharing one GEM point are watched once. A site with no mapped footprint nearby is not measured (GEM points are sometimes an
        office, not the mine); --allow-fallback restores the old circle. Ground claimed by more than one site, of any company, goes
        to the site whose GEM point is nearest, and ground nearer any other Indonesian coal mine GEM lists, tracked here or not, is
        left out: each outline is cut to its Voronoi cell among all of them, so neighbours' pits in crowded districts are not taken
        in and no hectare is counted twice. Each site also gets a growth limit (its cell, within RADIUS_KM + GROW_KM of the point) inside which the
        measurement step may add bare ground connected to the outline, for pits that have grown since the polygons were drawn.
        The oil-palm extent (industrial and smallholder, as of 2021) is cut to each outline's box and saved, so the measurement step
        can leave plantation replanting out of "newly green".
Output  taxonomy/climate-emissions/satellite/aoi.geojson, oilpalm/<site>.tif, footprint_idn.gpkg (cached subset of the polygons)

  python3 -I pipeline/satellite_aoi.py --tickers BUMI,PTBA --sites-out sites.json
"""
import argparse, json, sys, tempfile, urllib.request, zipfile
from pathlib import Path

FOOT_REC, PALM_REC = "https://zenodo.org/api/records/7894216", "https://zenodo.org/api/records/13379129"
DIR = Path("taxonomy/climate-emissions/satellite")
OUT, FOOT, PALM = DIR / "aoi.geojson", DIR / "footprint_idn.gpkg", DIR / "oilpalm"
RADIUS_KM, BUFFER_KM, FALLBACK_KM, GROW_KM = 15.0, 1.5, 6.0, 4.0
ALL_MINES = DIR / "gem_mines_idn.csv"   # every Indonesian coal mine GEM lists (operating, mothballed, closed), for the split


def utm_of(lat, lon):
    return (32700 if lat < 0 else 32600) + int((lon + 180) // 6) + 1


def footprints(gem):
    """Indonesian footprint polygons near any GEM coal mine; downloaded once, then read from the saved subset."""
    import geopandas as gpd
    from shapely.geometry import Point
    if FOOT.exists(): return gpd.read_file(FOOT)
    with tempfile.TemporaryDirectory() as d:
        rec = json.loads(urllib.request.urlopen(FOOT_REC, timeout=60).read())
        for f in rec["files"]:
            if f["key"].endswith((".shp", ".dbf", ".shx", ".prj", ".cpg")):
                print("  downloading", f["key"], file=sys.stderr); urllib.request.urlretrieve(f["links"]["self"], Path(d) / f["key"])
        poly = gpd.read_file(next(Path(d).glob("*.shp"))).to_crs(4326).cx[94:142, -11.5:6.5]
    pts = gpd.GeoSeries([Point(m["lon"], m["lat"]) for c in gem.values() for m in c.get("mines", []) if m.get("lat") is not None], crs=4326)
    near = poly[poly.intersects(pts.buffer(0.25).union_all())]          # about 25 km around any listed mine
    near = near.set_geometry(near.geometry.make_valid())[["geometry"]]
    FOOT.parent.mkdir(parents=True, exist_ok=True); near.to_file(FOOT, driver="GPKG")
    print(f"  saved {len(near)} footprint polygons near Indonesian coal mines ({FOOT.stat().st_size / 1e6:.1f} MB)", file=sys.stderr)
    return near


def palm_crops(feats):
    """Cut the oil-palm extent to each new outline's box (EPSG:4326 window) and save it next to the outlines."""
    import rasterio
    from rasterio.windows import from_bounds
    from rasterio.warp import transform_bounds
    todo = feats   # always recut: the growth limit can be larger than an earlier outline
    if not todo: return
    PALM.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        rec = json.loads(urllib.request.urlopen(PALM_REC, timeout=60).read())
        url = next(f["links"]["self"] for f in rec["files"] if "extent" in f["key"].lower())
        z = Path(d) / "extent.zip"; print("  downloading oil-palm extent", file=sys.stderr); urllib.request.urlretrieve(url, z)
        tifs = [n for n in zipfile.ZipFile(z).namelist() if n.lower().endswith(".tif")]
        from shapely.geometry import shape, box
        for f in todo:
            b = shape(f["properties"].get("limit") or f["geometry"]).bounds; site = f["properties"]["site"]; parts = []
            for n in tifs:
                with rasterio.open(f"/vsizip/{z}/{n}") as src:
                    tb = transform_bounds(src.crs, 4326, *src.bounds)
                    if not box(*tb).intersects(box(*b)): continue
                    w = from_bounds(*transform_bounds(4326, src.crs, *b), transform=src.transform).round_offsets().round_lengths()
                    parts.append((n, w))
            if not parts: f["properties"]["palmHa"] = 0; continue
            # merge the tiles that touch the box into one raster on the first tile's grid
            from rasterio.merge import merge
            srcs = [rasterio.open(f"/vsizip/{z}/{n}") for n, _ in parts]
            arr, tr = merge(srcs, bounds=transform_bounds(4326, srcs[0].crs, *b), nodata=0)
            prof = {"driver": "GTiff", "height": arr.shape[1], "width": arr.shape[2], "count": 1, "dtype": "uint8", "crs": srcs[0].crs,
                    "transform": tr, "compress": "deflate", "nodata": 0}
            with rasterio.open(PALM / f"{site}.tif", "w", **prof) as dst: dst.write(arr[:1].astype("uint8"))
            for s_ in srcs: s_.close()
            print(f"  oil palm cut for {site} from {len(parts)} tile(s)", file=sys.stderr)


def site_point(f, gem_pts):
    p = f["properties"]
    if "lat" in p: return p["lon"], p["lat"]
    return gem_pts[p["mines"][0]["id"]]


def main():
    import geopandas as gpd
    from shapely.geometry import Point, shape, MultiPoint, box
    from shapely.ops import unary_union, voronoi_diagram
    ap = argparse.ArgumentParser(); ap.add_argument("--tickers", required=True); ap.add_argument("--sites-out", default="")
    ap.add_argument("--allow-fallback", action="store_true"); a = ap.parse_args()
    gem = json.loads(Path("lib/wgj/gem.json").read_text())["companies"]
    gem_pts = {m["id"]: (m["lon"], m["lat"]) for c in gem.values() for m in c.get("mines", []) if m.get("lat") is not None}
    poly = footprints(gem)
    tickers = [x.strip() for x in a.tickers.split(",")]
    old = [f for f in (json.loads(OUT.read_text())["features"] if OUT.exists() else []) if f["properties"]["ticker"] not in tickers]
    raw, skipped = [], []
    for t in tickers:
        sites = {}
        for m in gem.get(t, {}).get("mines", []):
            if m["status"] != "Operating" or m.get("lat") is None: continue
            s = sites.setdefault((round(m["lat"], 4), round(m["lon"], 4)), {"mines": [], "lat": m["lat"], "lon": m["lon"]})
            s["mines"].append({"id": m["id"], "name": m["name"], "share": m["share"], "productionMt": m.get("production")})
        for (lat, lon), s in sites.items():
            utm = utm_of(lat, lon)
            pt = gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(utm).iloc[0]
            d = (RADIUS_KM + 30) / 111
            near = poly.cx[lon - d:lon + d, lat - d:lat + d].to_crs(utm)
            near = near.set_geometry(near.geometry.make_valid().buffer(0))
            near = near[near.geometry.distance(pt) <= RADIUS_KM * 1000]
            site = "_".join(m["id"] for m in s["mines"])
            if len(near):
                geom = unary_union(list(near.geometry)).buffer(BUFFER_KM * 1000); how = f"{len(near)} footprint polygons within {RADIUS_KM:g} km, widened by {BUFFER_KM:g} km"
            elif a.allow_fallback:
                geom = pt.buffer(FALLBACK_KM * 1000); how = f"no footprint polygon nearby: circle of {FALLBACK_KM:g} km around GEM's mine point"
            else:
                skipped.append({"site": site, "ticker": t, "mines": s["mines"], "why": "no mapped mine footprint within 10 km of GEM's point"})
                print(f"  {t} {[m['name'] for m in s['mines']]}: skipped, no mapped footprint nearby", file=sys.stderr); continue
            raw.append({"site": site, "ticker": t, "mines": s["mines"], "lat": lat, "lon": lon, "utm": utm, "geom": geom, "how": how, "fallback": not len(near)})
    # Voronoi cells among every watched site, old and new, in degrees (fine at this scale for a nearest-point split)
    import csv, math
    pts = [(r["lon"], r["lat"]) for r in raw] + [site_point(f, gem_pts) for f in old]
    def far(q): return all(math.hypot(q[0] - x, q[1] - y) > 0.002 for x, y in pts)   # about 200 m: same place as a watched site
    others = []
    for row in csv.DictReader(ALL_MINES.open()):
        q = (float(row["lon"]), float(row["lat"]))
        if far(q) and all(math.hypot(q[0] - x, q[1] - y) > 0.002 for x, y in others): others.append(q)
    print(f"  split among {len(pts)} watched sites and {len(others)} other Indonesian coal mines", file=sys.stderr)
    cells = voronoi_diagram(MultiPoint(pts + others), envelope=box(90, -15, 145, 10))
    def cell_of(lon, lat):
        q = Point(lon, lat); return next(c for c in cells.geoms if c.contains(q) or c.touches(q))
    feats = []
    for r in raw:
        c = gpd.GeoSeries([cell_of(r["lon"], r["lat"])], crs=4326).to_crs(r["utm"]).iloc[0]
        g = r["geom"].intersection(c); how = r["how"]
        if g.area < r["geom"].area * 0.98: how += f"; {(r['geom'].area - g.area) / 1e4:,.0f} ha nearer another mine left out"
        if g.area < 50 * 1e4:
            skipped.append({"site": r["site"], "ticker": r["ticker"], "mines": r["mines"], "why": "outline almost entirely nearer another mine"}); continue
        pt = gpd.GeoSeries([Point(r["lon"], r["lat"])], crs=4326).to_crs(r["utm"]).iloc[0]
        limit = c.intersection(pt.buffer((RADIUS_KM + GROW_KM) * 1000)).union(g)
        g4, l4 = (gpd.GeoSeries([x], crs=r["utm"]).to_crs(4326).iloc[0] for x in (g, limit))
        feats.append({"type": "Feature", "geometry": g4.__geo_interface__,
                      "properties": {"site": r["site"], "ticker": r["ticker"], "mines": r["mines"], "lat": r["lat"], "lon": r["lon"],
                                     "areaHa": round(g.area / 1e4), "how": how, "fallback": r["fallback"], "epsg": r["utm"], "limit": l4.__geo_interface__}})
        print(f"  {r['ticker']} {[m['name'] for m in r['mines']]}: {round(g.area / 1e4):,} ha ({how})", file=sys.stderr)
    palm_crops(feats)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    prev = json.loads(OUT.read_text()) if OUT.exists() else {}
    OUT.write_text(json.dumps({"type": "FeatureCollection", "source": "Tang and Werner (2023), Zenodo 7894216, CC BY 4.0; GEM Global Coal Mine Tracker",
                               "skipped": [x for x in prev.get("skipped", []) if x["ticker"] not in tickers] + skipped,
                               "features": old + feats}))
    if a.sites_out: Path(a.sites_out).write_text(json.dumps(sorted(f["properties"]["site"] for f in feats)))


if __name__ == "__main__":
    main()
