"""BPS WebAPI (webapi.bps.go.id) client for the Workers and Green Jobs regional baseline.

Modes
  discover  list provinces and districts, and search the variable catalogue of each domain for labour-force keywords;
            writes taxonomy/workers-green-jobs/bps/discovery/*.json so the variables can be chosen by reading them
  fetch     download the variables named in taxonomy/workers-green-jobs/bps/variables.json, for every domain listed there

The key comes from the BPS_API_KEY environment variable. BPS puts the key in the URL path, so this script never prints
or stores a request URL: logs show only the endpoint name, the domain and the variable id.
"""
import argparse, json, os, sys, time, urllib.parse, urllib.request
from pathlib import Path

BASE = "https://webapi.bps.go.id/v1/api"
OUT = Path("taxonomy/workers-green-jobs/bps")
# provinces with the companies' mines, plus the national domain
DOMAINS = {"0000": "Indonesia", "1600": "Sumatera Selatan", "6200": "Kalimantan Tengah",
           "6300": "Kalimantan Selatan", "6400": "Kalimantan Timur", "6500": "Kalimantan Utara"}
KEYWORDS = ["bekerja", "pengangguran", "angkatan kerja", "lapangan pekerjaan", "pertambangan"]


def key():
    k = os.environ.get("BPS_API_KEY", "").strip()
    if not k: sys.exit("BPS_API_KEY is not set")
    return k


def get(path, label, **query):
    """path: list of name/value segments before the key, e.g. ['list','model','var','domain','6400']."""
    seg = "/".join(urllib.parse.quote(str(p), safe="") for p in path)
    url = f"{BASE}/{seg}/key/{key()}/" + (("?" + urllib.parse.urlencode(query)) if query else "")
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "sanara-ai"}), timeout=60) as r:
                d = json.load(r)
            if d.get("status") not in (None, "OK") and d.get("data-availability") != "available":
                print(f"   {label}: {d.get('status')} {d.get('data-availability', '')}".rstrip())
            return d
        except Exception as e:  # never echo the URL
            print(f"   {label}: attempt {attempt + 1} failed ({type(e).__name__})")
            time.sleep(3 * (attempt + 1))
    return None


def pages(path, label, **query):
    """Walk a paginated list endpoint and return all rows."""
    rows, page = [], 1
    while True:
        d = get(path, f"{label} p{page}", page=page, **query)
        if not d or d.get("data-availability") != "available" or not isinstance(d.get("data"), list) or len(d["data"]) < 2:
            break
        meta, items = d["data"][0], d["data"][1]
        rows += items
        if page >= int(meta.get("pages", 1)): break
        page += 1
    return rows


def discover():
    out = OUT / "discovery"; out.mkdir(parents=True, exist_ok=True)
    prov = pages(["domain", "type", "prov"], "provinces")
    print(f"provinces: {len(prov)} (key works)" if prov else "provinces: none returned; check the key")
    if not prov: sys.exit(1)
    (out / "provinces.json").write_text(json.dumps(prov, ensure_ascii=False, indent=1))
    for d in DOMAINS:
        if d == "0000": continue
        kab = pages(["domain", "type", "kabbyprov", "prov", d], f"districts {d}")
        (out / f"districts_{d}.json").write_text(json.dumps(kab, ensure_ascii=False, indent=1))
        print(f"districts {d} {DOMAINS[d]}: {len(kab)}")
    for d, name in DOMAINS.items():
        found = {}
        for kw in KEYWORDS:
            for v in pages(["list", "model", "var", "domain", d], f"vars {d} '{kw}'", keyword=kw):
                found[str(v.get("var_id"))] = {k: v.get(k) for k in ("var_id", "title", "sub_id", "sub_name", "unit", "def", "notes", "vertical")}
        (out / f"variables_{d}.json").write_text(json.dumps(sorted(found.values(), key=lambda x: str(x["title"])), ensure_ascii=False, indent=1))
        print(f"variables {d} {name}: {len(found)} matching {', '.join(KEYWORDS)}")


def fetch():
    spec = json.loads((OUT / "variables.json").read_text())
    data = OUT / "data"; data.mkdir(parents=True, exist_ok=True)
    manifest = {"fetched": time.strftime("%Y-%m-%d"), "files": []}
    for item in spec["variables"]:
        for d in item.get("domains", spec.get("domains", list(DOMAINS))):
            r = get(["list", "model", "data", "domain", d, "var", item["var_id"]], f"data {d} var {item['var_id']}")
            if not r or r.get("data-availability") != "available":
                print(f"   {d} var {item['var_id']}: not available"); continue
            f = data / f"{item['name']}_{d}.json"
            f.write_text(json.dumps(r, ensure_ascii=False, indent=1))
            manifest["files"].append({"file": f.name, "var_id": item["var_id"], "domain": d})
            print(f"{d} var {item['var_id']} {item['name']}: saved")
    (data / "manifest.json").write_text(json.dumps(manifest, indent=1))
    if not manifest["files"]: sys.exit("nothing fetched")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["discover", "fetch"])
    a = ap.parse_args()
    discover() if a.mode == "discover" else fetch()
