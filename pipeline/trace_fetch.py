"""Climate TRACE: download the latest inventory release from Zenodo and keep the Indonesian assets of the subsectors we trace.

    python3 -I pipeline/trace_fetch.py [--country IDN]

Climate TRACE publishes each monthly release on Zenodo as one ZIP per sector. From the sector packages named in SECTORS this
script streams only the CSVs of the subsectors in SUBSECTORS (asset emissions, confidence, ownership), keeps the rows of
the chosen country, and writes them to taxonomy/climate-emissions/trace/. The ZIPs are read straight from the download and
never kept, so the job needs only the disk for one package. A small manifest records the release used.

The API asks users to keep volume low, so the bulk release is used instead of per-asset calls.
"""
import argparse, csv, io, json, pathlib, re, sys, urllib.request, zipfile, datetime, tempfile, shutil

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "taxonomy" / "climate-emissions" / "trace"
# any record of the Climate TRACE Emissions Inventory concept; /versions/latest resolves to the newest release
RECORD = "https://zenodo.org/api/records/20414751/versions/latest"
SECTORS = ("fossil_fuel_operations", "power")
SUBSECTORS = ("coal-mining", "electricity-generation")
UA = {"User-Agent": "sanara-ai research (climate trace bulk download)"}
csv.field_size_limit(10**8)


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return json.loads(r.read())


def download(url, dest):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f, length=8 << 20)


def wanted(name):
    base = name.rsplit("/", 1)[-1]
    # file names vary by release (coal-mining_emissions_sources.csv, fossil_fuel_operations_coal-mining_emissions_sources_v5.csv, ...)
    # v5.13+ ships Parquet; earlier releases CSV. Uncertainty files are not needed.
    return base.lower().endswith((".csv", ".parquet")) and any(s in base for s in SUBSECTORS) and "country" not in base.lower() and "uncertainty" not in base


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--country", default="IDN"); a = ap.parse_args()
    rec = get_json(RECORD)
    files = {f["key"]: f["links"]["self"] for f in rec.get("files", [])}
    print(f"release: {rec.get('metadata', {}).get('version')} ({rec.get('id')}), {len(files)} files")
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {"record": rec.get("id"), "version": rec.get("metadata", {}).get("version"), "published": rec.get("metadata", {}).get("publication_date"),
                "country": a.country, "fetched": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "files": {}}
    sources = set()
    zips = sorted(k for k in files if k.endswith(".zip"))
    print("packages:", ", ".join(zips))
    packages = []
    for sector in SECTORS:
        # newer releases ship one ZIP per subsector (power_electricity-generation.zip); older ones one per sector
        own = [k for k in zips if k.startswith(sector) and any(s in k for s in SUBSECTORS)]
        packages += own or [k for k in zips if k == f"{sector}.zip"]
        if not own and f"{sector}.zip" not in zips: print(f"!! {sector}: no package for {SUBSECTORS} in this release", file=sys.stderr)
    for key in packages:
        with tempfile.TemporaryDirectory() as tmp:
            zp = pathlib.Path(tmp) / key
            print(f"downloading {key} ..."); download(files[key], zp)
            with zipfile.ZipFile(zp) as z:
                names = sorted((n for n in z.namelist() if wanted(n)), key=lambda n: "ownership" in n)   # sources first, so ownership can be filtered by id
                if not names: print(f"!! {key}: no matching CSV; contents: {z.namelist()[:40]}", file=sys.stderr)
                for n in names:
                    base = n.rsplit("/", 1)[-1]; kept = 0
                    if base.endswith(".parquet"):   # filter in Arrow, write the same CSV the rest of the pipeline reads
                        import pyarrow.parquet as pq, pyarrow.compute as pc, pyarrow.csv as pcsv
                        z.extract(n, tmp); tb = pq.read_table(pathlib.Path(tmp) / n)
                        own = "ownership" in base
                        m = pc.equal(tb["iso3_country"], a.country) if "iso3_country" in tb.column_names else None
                        if own and "source_id" in tb.column_names:
                            ids = pc.is_in(pc.cast(tb["source_id"], "string"), value_set=__import__("pyarrow").array(sorted(sources), "string"))
                            m = ids if m is None else pc.or_kleene(pc.fill_null(m, False), ids)
                        tb = tb.filter(m) if m is not None else tb.slice(0, 0)
                        if not own and "source_id" in tb.column_names: sources.update(str(x) for x in tb["source_id"].to_pylist())
                        import pyarrow as pa
                        # list columns (e.g. ownership chains) are written as "a;b;c" text: CSV has no list type
                        for i, f in enumerate(tb.schema):
                            if pa.types.is_list(f.type) or pa.types.is_large_list(f.type):
                                tb = tb.set_column(i, f.name, pa.array([None if v is None else ";".join(map(str, v)) for v in tb.column(i).to_pylist()], pa.string()))
                        # monthly rows are summed to one row per asset, gas and year: the checks compare annual figures
                        if not own and {"source_id", "start_time", "gas", "emissions_quantity"} <= set(tb.column_names):
                            yr = pc.utf8_slice_codeunits(pc.cast(tb["start_time"], pa.string()), 0, 4)
                            tb = tb.append_column("year", yr)
                            keys = [c for c in ("source_id", "source_name", "iso3_country", "subsector", "year", "gas") if c in tb.column_names]
                            nums = [c for c in ("emissions_quantity", "activity", "capacity") if c in tb.column_names and pa.types.is_floating(tb.schema.field(c).type) or c in tb.column_names and pa.types.is_integer(tb.schema.field(c).type)]
                            tb = tb.group_by(keys).aggregate([(c, "sum") for c in nums if c != "capacity"] + ([("capacity", "max")] if "capacity" in nums else []))
                        elif not own and {"source_id", "start_time"} <= set(tb.column_names):   # confidence: one row per asset, gas and year
                            tb = tb.append_column("year", pc.utf8_slice_codeunits(pc.cast(tb["start_time"], pa.string()), 0, 4))
                            keys = [c for c in ("source_id", "year", "gas") if c in tb.column_names]
                            rest = [c for c in tb.column_names if c not in keys + ["start_time", "end_time"]]
                            tb = tb.group_by(keys, use_threads=False).aggregate([(c, "first") for c in rest])
                        base = base[:-8] + ".csv"; pcsv.write_csv(tb, OUT / base); kept = tb.num_rows
                        manifest["files"][base] = {"rows": kept, "columns": tb.column_names}
                        print(f"  {base}: {kept} rows for {a.country}"); (pathlib.Path(tmp) / n).unlink()
                        continue
                    with z.open(n) as raw, open(OUT / base, "w", newline="") as out:
                        rd = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", newline=""))
                        wr = csv.DictWriter(out, fieldnames=rd.fieldnames); wr.writeheader()
                        own = "ownership" in base
                        for row in rd:
                            if own:
                                if row.get("source_id") not in sources and row.get("iso3_country") != a.country: continue
                            else:
                                if row.get("iso3_country") != a.country: continue
                                sources.add(row.get("source_id"))
                            wr.writerow(row); kept += 1
                    manifest["files"][base] = {"rows": kept, "columns": rd.fieldnames}
                    print(f"  {base}: {kept} rows for {a.country}")
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    sys.stdout.flush()
    if not manifest["files"]: sys.exit("nothing written")


if __name__ == "__main__":
    main()
