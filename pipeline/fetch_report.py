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
BROWSER = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,id;q=0.8",
}


def opener():
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar)), jar


def fetch(url, headers, op=None):
    """(status, body bytes or None, note)."""
    try:
        with (op or urllib.request.build_opener()).open(urllib.request.Request(url, headers=headers), timeout=180) as r:
            body = r.read(MAX_MB * 1_000_000 + 1)
            return r.status, body, r.headers.get("Content-Type", "")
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
        if st == 200 and body and body.startswith(b"%PDF"):
            if len(body) > MAX_MB * 1_000_000: return None, f"over {MAX_MB} MB, not saved"
            return body, how
        print(f"   {how}: status {st}, {'not a PDF' if body else note}", flush=True)
        time.sleep(3)
    return None, "no method returned a PDF"


def list_links(page, match):
    op, _ = opener()
    st, body, note = fetch(page, BROWSER, op)
    if not body: sys.exit(f"could not read {page}: status {st} {note}")
    html = body.decode("utf-8", "replace")
    links = sorted({urllib.parse.urljoin(page, l) for l in re.findall(r'href=["\']([^"\']+\.pdf[^"\']*)["\']', html, re.I)})
    links = [l for l in links if not match or re.search(match, l, re.I)]
    print(f"{len(links)} PDF links on {page}" + (f" matching {match!r}" if match else ""))
    for l in links: print("  ", l)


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
