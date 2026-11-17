"""One-off test: can GitHub's servers download report PDFs from issuer and exchange sites, and which method works?

Downloads nothing to the repository. For each link it tries three methods in turn and prints, for each attempt,
the HTTP status, content type, size and whether the body is a real PDF. It also lists the PDF links found on
BNI's English sustainability report page, to find the 2022 report's address.
Usage: python pipeline/fetch_test.py
"""
import http.cookiejar, re, time, urllib.parse, urllib.request

TESTS = [
    ("BBNI SR 2025 EN", "https://bni.co.id/portals/1/BNI/Perusahaan/HubunganInvestor/Docs/SR-BNI-2025-EN.pdf", "https://www.bni.co.id/en-us/investors/sustainability-report"),
    ("BBNI SR 2024 EN", "https://www.bni.co.id/Portals/1/BNI/Perusahaan/HubunganInvestor/Docs/SR-BNI-2024-ENG.pdf", "https://www.bni.co.id/en-us/investors/sustainability-report"),
    ("BBNI SR 2023 EN", "https://www.bni.co.id/Portals/1/BNI/Perusahaan/HubunganInvestor/Docs/SR-BNI-2023-ENG-final_highres.pdf", "https://www.bni.co.id/en-us/investors/sustainability-report"),
    ("BBNI FS 2025", "https://www.bni.co.id/Portals/1/BNI/Perusahaan/HubunganInvestor/Docs/2025/LKFS-BNI-Bilingual-31-Des2025.pdf", "https://www.bni.co.id/en-us/investors/financial-statements"),
    ("BMRI AR 2025 (bank site)", "https://www.bankmandiri.co.id/documents/38265486/0/%5BFINAL+-+2904%5D+ANNUAL+REPORT+BMRI+2025+%281%29.pdf/da87ca86-a02b-f394-b2e4-1ff3f268c0ee?t=1777514285182", "https://www.bankmandiri.co.id/en/web/ir"),
    ("BMRI AR 2025 (exchange)", "https://www.idx.co.id/StaticData/NewsAndAnnouncement/ANNOUNCEMENTSTOCK/From_EREP/202603/05a50be8c7_05986e6351.pdf", "https://www.idx.co.id/"),
]
PAGES = ["https://www.bni.co.id/en-us/investors/sustainability-report"]

BROWSER = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,id;q=0.8",
}


def get(url, headers, opener=None, limit=None):
    """(status, content type, bytes read, starts with %PDF, note). Reads the whole body unless limit is set."""
    req = urllib.request.Request(url, headers=headers)
    try:
        with (opener or urllib.request.build_opener()).open(req, timeout=120) as r:
            first = r.read(8); n = len(first)
            while True:
                if limit and n >= limit: break
                chunk = r.read(1 << 20)
                if not chunk: break
                n += len(chunk)
            return r.status, r.headers.get("Content-Type", ""), n, first.startswith(b"%PDF"), ""
    except urllib.error.HTTPError as e:
        body = e.read(400).decode("utf-8", "replace").replace("\n", " ")
        return e.code, e.headers.get("Content-Type", ""), 0, False, body[:160]
    except Exception as e:
        return None, "", 0, False, f"{type(e).__name__}: {str(e)[:160]}"


def show(label, method, res):
    st, ct, n, pdf, note = res
    ok = "PDF OK" if pdf and st == 200 else "no PDF"
    print(f"  {method:<28} status {st}  {ok:<6}  {n / 1e6:6.1f} MB  {ct[:40]}  {note}", flush=True)
    return pdf and st == 200


def main():
    for label, url, page in TESTS:
        print(f"\n== {label}\n   {url}", flush=True)
        if show(label, "1 plain script", get(url, {"User-Agent": "Python-urllib/3.12"})): continue
        time.sleep(2)
        if show(label, "2 browser headers+referer", get(url, {**BROWSER, "Referer": page})): continue
        time.sleep(2)
        jar = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        st = get(page, BROWSER, op, limit=2_000_000)
        print(f"  {'  (visit page for cookies)':<28} status {st[0]}  cookies {len(jar)}  {st[4]}", flush=True)
        time.sleep(2)
        show(label, "3 after visiting the page", get(url, {**BROWSER, "Referer": page}, op))
        time.sleep(2)

    for page in PAGES:
        print(f"\n== PDF links on {page}", flush=True)
        req = urllib.request.Request(page, headers=BROWSER)
        try:
            html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
            links = sorted(set(re.findall(r'href="([^"]+\.pdf[^"]*)"', html, re.I)))
            print(f"  page size {len(html):,} chars, {len(links)} PDF links", flush=True)
            for l in links: print("  ", urllib.parse.urljoin(page, l), flush=True)
        except Exception as e:
            print(f"  could not read the page: {type(e).__name__}: {str(e)[:200]}", flush=True)


if __name__ == "__main__":
    main()
