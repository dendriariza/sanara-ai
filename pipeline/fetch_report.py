"""Download report PDFs into reports/ from the issuer's own website, on GitHub's servers.

Each file is tried three ways, stopping at the first that returns a real PDF:
  1. a plain request;
  2. the request a browser sends, with the report page as the referrer;
  3. the same after opening the report page first, so the site can set its cookie.
Nothing is saved unless the body starts with %PDF. Sites that need a human check or a login are not attempted.
One file at a time, with a pause between requests.

Usage:
  python pipeline/fetch_report.py --get "BBNI_SR_2024.pdf=https://...pdf" [--get ...] --page https://.../report-page
  python pipeline/fetch_report.py --list https://.../report-page [--match 2022]
"""
import argparse, http.cookiejar, pathlib, re, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "reports"
NAME = re.compile(r"^[A-Z]{3,5}_[A-Z]{2,6}(?:_[A-Z]{2,8})?_\d{4}\.pdf$")      # TICKER_KIND_YEAR.pdf, e.g. BBNI_SR_2024.pdf
MAX_MB = 95                                                                   # GitHub refuses files over 100 MB
DL_MB = 400                                                                   # larger downloads are compressed to fit (shrink)
BROWSER = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,id;q=0.8",
}


def opener():
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar)), jar


def shrink(body):
    """Recompress an oversized PDF with Ghostscript (images to 150 dpi); text and page numbering are unchanged."""
    import shutil, subprocess, tempfile
    if not shutil.which("gs"): return None
    with tempfile.TemporaryDirectory() as d:
        src, dst = pathlib.Path(d) / "in.pdf", pathlib.Path(d) / "out.pdf"; src.write_bytes(body)
        r = subprocess.run(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pdfwrite", "-dPDFSETTINGS=/ebook", f"-sOutputFile={dst}", str(src)],
                           capture_output=True, timeout=1500)
        return dst.read_bytes() if r.returncode == 0 and dst.exists() else None


def read_all(r):
    """Read until the server stops; a dropped connection returns what arrived so the caller can resume."""
    out = bytearray()
    while len(out) <= DL_MB * 1_000_000:
        try:
            chunk = r.read(1 << 20)
        except Exception:
            break
        if not chunk: break
        out += chunk
    return bytes(out)


def fetch(url, headers, op=None):
    """(status, body bytes or None, note)."""
    try:
        o = op or urllib.request.build_opener()
        with o.open(urllib.request.Request(url, headers=headers), timeout=180) as r:
            st, ctype, want = r.status, r.headers.get("Content-Type", ""), int(r.headers.get("Content-Length") or 0)
            body = read_all(r)
        # some servers drop large downloads part-way: resume with Range requests until the length is complete
        for _ in range(8):
            if not want or len(body) >= want: break
            print(f"   incomplete ({len(body):,} of {want:,} bytes), resuming", flush=True)
            try:
                with o.open(urllib.request.Request(url, headers={**headers, "Range": f"bytes={len(body)}-"}), timeout=180) as r2:
                    if r2.status != 206: break
                    body += read_all(r2)
            except Exception as e:
                print(f"   resume failed: {type(e).__name__}", flush=True)
        if want and len(body) < want:
            return None, None, f"incomplete download: {len(body):,} of {want:,} bytes"
        return st, body, ctype
    except urllib.error.HTTPError as e:
        return e.code, None, e.reason
    except Exception as e:
        return None, None, f"{type(e).__name__}: {str(e)[:120]}"


def get_pdf(url, page):
    page = page or f"{urllib.parse.urlsplit(url).scheme}://{urllib.parse.urlsplit(url).netloc}/"
    tries = [("plain request", lambda: fetch(url, {"User-Agent": "Python-urllib/3.12"})),
             ("browser request", lambda: fetch(url, {**BROWSER, "Referer": page}))]
    def via_page():
        op, jar = opener()
        fetch(page, BROWSER, op); time.sleep(2)
        return fetch(url, {**BROWSER, "Referer": page}, op)
    tries.append(("after opening the report page", via_page))
    for how, go in tries:
        st, body, note = go()
        if st == 200 and body and body.startswith(b"%PDF") and b"%%EOF" not in body[-2048:]:
            print(f"   {how}: PDF has no end marker, treated as incomplete", flush=True); time.sleep(3); continue
        if st == 200 and body and body.startswith(b"%PDF"):
            if len(body) > MAX_MB * 1_000_000:
                small = shrink(body)
                if small is None or len(small) > MAX_MB * 1_000_000:
                    return None, f"over {MAX_MB} MB even after compressing, not saved"
                print(f"   compressed {len(body) / 1e6:.0f} MB -> {len(small) / 1e6:.0f} MB (images downsampled; text unchanged)", flush=True)
                body = small
            return body, how
        print(f"   {how}: status {st}, {'not a PDF' if body else note}", flush=True)
        time.sleep(3)
    return None, "no method returned a PDF"


PDF_ANY = re.compile(r'(?:https?:)?[\\/]*[A-Za-z0-9_.~%:/\\-]+\.pdf', re.I)


def pdfs_in(text, base):
    """Every .pdf address written anywhere in a page or data file, whether in a link or inside the data a page is built from."""
    out = set()
    for l in re.findall(r'href=["\']([^"\']+\.pdf[^"\']*)["\']', text, re.I): out.add(urllib.parse.urljoin(base, l))
    for l in PDF_ANY.findall(text):
        l = l.replace("\\/", "/").replace("\\", "")
        if len(l) > 8: out.add(urllib.parse.urljoin(base, l))
    return out


def list_links(page, match):
    """PDF addresses on a report page. Many sites build the list in the browser from a data address; when the page itself has none,
    the page's own scripts are read for data addresses on the same site, and those are read too. Nothing behind a login is tried."""
    op, _ = opener()
    st, body, note = fetch(page, BROWSER, op)
    if not body: sys.exit(f"could not read {page}: status {st} {note}")
    html = body.decode("utf-8", "replace")
    site = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(page))
    links = pdfs_in(html, page); seen = {}
    if not links:
        b = re.search(r'<base[^>]+href=["\']([^"\']+)["\']', html)                    # relative script names resolve against <base>, not the page
        root = urllib.parse.urljoin(page, b.group(1)) if b else page
        scripts = [urllib.parse.urljoin(root, x) for x in re.findall(r'<script[^>]+src=["\']([^"\']+)["\']', html)]
        scripts += [urllib.parse.urljoin(root, x) for x in re.findall(r'<link[^>]+href=["\']([^"\']+\.js)["\']', html)]
        scripts = [x for x in scripts if x.startswith(site)][:25]
        print(f"no PDF links in the page itself; reading {len(scripts)} of its scripts for data addresses")
        apis = set()
        done = set()
        while scripts and len(done) < 40:
            src = scripts.pop(0)
            if src in done: continue
            done.add(src); time.sleep(1); st, js, _ = fetch(src, {**BROWSER, "Referer": page}, op)
            if not js: print(f"   script {src}: status {st}"); continue
            js = js.decode("utf-8", "replace")
            more = {urllib.parse.urljoin(src, x) for x in re.findall(r'["\'`]((?:\.{0,2}/)?[A-Za-z0-9_./-]+\.js)["\'`]', js)}        # the parts a script loads later
            scripts += sorted(x for x in more if x.startswith(site) and x not in done)
            if js.lstrip().lower().startswith("<!doctype") or js.lstrip().startswith("<html"): print(f"   script {src.rsplit('/', 1)[-1]}: the site returned a page, not a script"); continue
            hints = sorted(set(re.findall(r'[A-Za-z0-9_:/.-]{0,60}(?:/api/|apiUrl|baseUrl|storage/)[A-Za-z0-9_:/.?=&-]{0,60}', js)))[:14]
            print(f"   script {src.rsplit('/', 1)[-1]}: {len(js):,} characters; {len(more)} further parts" + ("; mentions: " + " | ".join(hints) if hints else ""))
            for a in re.findall(r'["\'`]((?:https?://[^"\'`\s]+)?/api/[A-Za-z0-9_./?=&{}$-]*)["\'`]', js): apis.add(a)
            for x in re.findall(r'["\'`](https?://[^"\'`\s]+)["\'`]', js):
                if "api" in x.lower() and urllib.parse.urlsplit(x).netloc.endswith(urllib.parse.urlsplit(page).netloc.replace("www.", "")): apis.add(x)
        for a in sorted(apis)[:60]: print("   data address:", a)
        words = [w for w in re.split(r"[^a-z]+", urllib.parse.urlsplit(page).path.lower()) if len(w) > 3]
        for a in sorted(apis):
            if a.lower().split("?")[0].endswith(".pdf"): links.add(urllib.parse.urljoin(site + "/", a)); continue       # a document named in the script itself
            if "$" in a or "{" in a or not any(w in a.lower() for w in words + ["report", "laporan", "document", "file", "download"]): continue
            u = urllib.parse.urljoin(site + "/", a)
            if not u.startswith(site): continue
            time.sleep(1); st, data, _ = fetch(u, {**BROWSER, "Accept": "application/json, */*", "Referer": page}, op)
            if not data or st != 200: print(f"   {u}: status {st}"); continue
            text = data.decode("utf-8", "replace"); found = pdfs_in(text, site + "/")
            print(f"   {u}: {len(text):,} characters, {len(found)} PDF addresses")
            for l in found:
                i = text.replace("\\/", "/").find(l.rsplit("/", 1)[-1]); seen[l] = re.sub(r"\s+", " ", text[max(0, i - 260):i])[-260:] if i >= 0 else ""
            links |= found
    links = sorted(l for l in links if not match or re.search(match, l + " " + seen.get(l, ""), re.I))
    print(f"{len(links)} PDF links on {page}" + (f" matching {match!r}" if match else ""))
    for l in links: print("  ", l, ("   << " + seen[l]) if seen.get(l) else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--get", action="append", default=[], help="NAME=URL; may be repeated")
    ap.add_argument("--page", default="", help="the report page the links appear on, used as referrer and for its cookie")
    ap.add_argument("--list", default="", help="list the PDF links on this page instead of downloading")
    ap.add_argument("--match", default="", help="with --list: only links matching this pattern")
    a = ap.parse_args()
    if a.list: return list_links(a.list, a.match)
    if not a.get: sys.exit("nothing to fetch")
    failed = 0
    for item in a.get:
        name, _, url = item.strip().partition("=")
        name, url = name.strip(), url.strip()
        if not NAME.match(name) or not url.startswith("https://"):
            print(f"!! skipped {item!r}: needs NAME=https://... with NAME like BBNI_SR_2024.pdf"); failed += 1; continue
        print(f"== {name}  <-  {url}", flush=True)
        body, how = get_pdf(url, a.page)
        if body is None:
            print(f"!! {name}: {how}"); failed += 1; continue
        (OUT / name).write_bytes(body)
        print(f"   saved {len(body) / 1e6:.1f} MB ({how})", flush=True)
        time.sleep(3)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
