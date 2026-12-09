"""Areas to watch from space: one outline per coal mine, from the global mining-footprint polygons. Runs on GitHub Actions.

Source  Tang, L. and Werner, T.T. (2023), Global mining footprint mapped from high-resolution satellite imagery, Communications
        Earth & Environment 4:134; polygons on Zenodo (record 7894216), CC BY 4.0. Pits, waste dumps, ponds and plant, drawn from
        imagery of about 2019.
Method  For each operating GEM mine of the companies asked for, keep the footprint polygons that come within RADIUS_KM of
        the GEM mine point, merge them and widen the result by BUFFER_KM so that land opened since the polygons were drawn is inside.
        Mines that share one GEM point are watched once. A mine with no polygon nearby gets a circle of FALLBACK_KM, flagged.
        The outline says where to look, not who holds the land: attribution to the company comes from GEM's mine ownership.
Output  taxonomy/climate-emissions/satellite/aoi.geojson

  python3 -I pipeline/satellite_aoi.py --tickers ITMG,GEMS
"""
import argparse, json, sys, tempfile, urllib.request
from pathlib import Path

RECORD = "https://zenodo.org/api/records/7894216"
OUT = Path("taxonomy/climate-emissions/satellite/aoi.geojson")
RADIUS_KM, BUFFER_KM, FALLBACK_KM = 10.0, 1.5, 6.0


def main():
    import geopandas as gpd
    from shapely.geometry import Point
    from shapely.ops import unary_union
    ap = argparse.ArgumentParser(); ap.add_argument("--tickers", required=True); a = ap.parse_args()
    gem = json.loads(Path("lib/wgj/gem.json").read_text())["companies"]
    sites = {}
    for t in a.tickers.split(","):
        for m in gem.get(t.strip(), {}).get("mines", []):
            if m["status"] != "Operating" or m.get("lat") is None: continue
            key = (round(m["lat"], 4), round(m["lon"], 4))
            s = sites.setdefault(key, {"ticker": t.strip(), "mines": [], "lat": m["lat"], "lon": m["lon"]})
            s["mines"].append({"id": m["id"], "name": m["name"], "share": m["share"], "productionMt": m.get("production")})
    print(f"{len(sites)} sites", file=sys.stderr)

    with tempfile.TemporaryDirectory() as d:
        rec = json.loads(urllib.request.urlopen(RECORD, timeout=60).read())
        for f in rec["files"]:
            if f["key"].endswith((".shp", ".dbf", ".shx", ".prj", ".cpg")):
                print("  downloading", f["key"], file=sys.stderr)
                urllib.request.urlretrieve(f["links"]["self"], Path(d) / f["key"])
        shp = next(Path(d).glob("*.shp"))
        # Indonesia's box only, to keep memory small
        poly = gpd.read_file(shp, bbox=None).to_crs(4326)
        poly = poly.cx[94:142, -11.5:6.5]
    print(f"{len(poly)} footprint polygons in Indonesia's box", file=sys.stderr)

    feats = []
    for (lat, lon), s in sites.items():
        utm = 32700 + int((lon + 180) // 6) + 1 if lat < 0 else 32600 + int((lon + 180) // 6) + 1
        pt = gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(utm).iloc[0]
        d = (RADIUS_KM + 30) / 111
        near = poly.cx[lon - d:lon + d, lat - d:lat + d].to_crs(utm)
        near = near.set_geometry(near.geometry.make_valid().buffer(0))
        near = near[near.geometry.distance(pt) <= RADIUS_KM * 1000]   # edge within reach, so large pits whose centre is far still count
        if len(near):
            geom = unary_union(list(near.geometry)).buffer(BUFFER_KM * 1000); how = f"{len(near)} footprint polygons within {RADIUS_KM:g} km, widened by {BUFFER_KM:g} km"
        else:
            geom = pt.buffer(FALLBACK_KM * 1000); how = f"no footprint polygon nearby: circle of {FALLBACK_KM:g} km around GEM's mine point"
        g = gpd.GeoSeries([geom], crs=utm)
        feats.append({"type": "Feature", "geometry": json.loads(g.to_crs(4326).to_json())["features"][0]["geometry"],
                      "properties": {"site": "_".join(m["id"] for m in s["mines"]), "ticker": s["ticker"], "mines": s["mines"],
                                     "areaHa": round(geom.area / 1e4), "how": how, "fallback": not len(near), "epsg": utm}})
        print(f"  {s['ticker']} {[m['name'] for m in s['mines']]}: {round(geom.area / 1e4):,} ha ({how})", file=sys.stderr)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    old = json.loads(OUT.read_text())["features"] if OUT.exists() else []
    keep = [f for f in old if f["properties"]["site"] not in {x["properties"]["site"] for x in feats}]
    OUT.write_text(json.dumps({"type": "FeatureCollection", "source": "Tang and Werner (2023), Zenodo 7894216, CC BY 4.0; GEM Global Coal Mine Tracker",
                               "features": keep + feats}))


if __name__ == "__main__":
    main()
