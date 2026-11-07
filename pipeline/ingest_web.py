"""Tier 2 — crawl an issuer's OFFICIAL website into one `web_snapshot` document so the normal pipeline can read it.

Polite, bounded crawl:
  * respects robots.txt; identifies as SANARA-Intelligence; ~1 request/second; same registered domain only
  * candidate URLs = seeds (issuer_web_sources) + sitemap.xml entries + links on seed pages
  * URLs are kept only if the URL or link text matches the datapoint keyword set (sustainability, karir/career, green,
    hijau, pelatihan, keberagaman, K3 ...), up to --max-pages (default 40)
  * each kept URL becomes one page: main text only (scripts, styles, nav, header, footer removed), with URL and timestamp

The document's fiscal_year is the reporting year being filled (website = current state, used as supplementary evidence
for that year; the QC row says so). Re-running creates a new snapshot document (point-in-time), it never overwrites.

  export DATABASE_URL=... [SUPABASE_URL=... SUPABASE_SECRET_KEY=...]
  python3 -I pipeline/ingest_web.py --ticker BBRI --fy 2025 [--max-pages 40] [--dry-run]
"""
import argparse, datetime as dt, hashlib, http.cookiejar, json, os, re, sys, time, urllib.parse, urllib.request, urllib.robotparser
from html.parser import HTMLParser
sys.path.insert(0, os.path.dirname(__file__))
from common import db, page_kind  # noqa: E402

UA = "Mozilla/5.0 (compatible; SANARA-Intelligence/1.0; +https://sanara.ai) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
DELAY = 1.0
URL_TERMS = [
    "sustainab", "keberlanjutan", "berkelanjutan", "esg", "csr", "tjsl", "green", "hijau", "climate", "iklim",
    "karir", "karier", "career", "talent", "rekrutmen", "recruit", "people", "sdm", "human-capital", "human capital",
    "pelatihan", "training", "learning", "academy", "akademi", "corporate-university", "corpu",
    "diversity", "keberagaman", "inklusi", "inclusion", "k3", "safety", "keselamatan",
    "transition", "transisi", "net-zero", "netzero", "emisi", "about", "tentang", "governance", "tata-kelola",
]
SKIP = re.compile(r"\.(pdf|jpg|jpeg|png|gif|svg|zip|xlsx?|docx?|pptx?|mp4|webp)(\?|$)|/(login|logout|search|cari|tag|print)\b|[?&](lang|page)=", re.I)


class TextExtractor(HTMLParser):
    DROP = {"script", "style", "noscript", "svg", "nav", "header", "footer", "form", "iframe", "button", "select"}

    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base, self.skip, self.parts, self.links, self._a, self.title, self._in_title = base, 0, [], [], None, "", False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in self.DROP: self.skip += 1
        if tag == "title": self._in_title = True
        if tag == "a" and a.get("href"): self._a = [urllib.parse.urljoin(self.base, a["href"]), ""]
        if tag in ("p", "div", "li", "br", "tr", "h1", "h2", "h3", "h4", "section", "article", "td"): self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.DROP and self.skip: self.skip -= 1
        if tag == "title": self._in_title = False
        if tag == "a" and self._a: self.links.append(tuple(self._a)); self._a = None

    def handle_data(self, data):
        if self._in_title: self.title += data
        if self._a is not None: self._a[1] += data
        if not self.skip: self.parts.append(data)

    def text(self):
        t = "".join(self.parts)
        t = re.sub(r"[ \t\r\f\v]+", " ", t)
        t = re.sub(r"\n\s*\n+", "\n", t)
        return t.strip()


def domain_root(host):
    parts = host.lower().split(".")
    return ".".join(parts[-3:]) if parts[-2:] in (["co", "id"], ["or", "id"], ["go", "id"]) else ".".join(parts[-2:])


OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
ERROR_PAGE = re.compile(r"/(404|error|not-?found|halaman-tidak-ditemukan)\b", re.I)


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xml;q=0.9,*/*;q=0.5",
                                               "Accept-Language": "id-ID,id;q=0.9,en;q=0.8"})
    with OPENER.open(req, timeout=30) as r:
        ctype = r.headers.get("Content-Type", "")
        return r.geturl(), ctype, r.read(3_000_000)


def relevant(url, anchor=""):
    s = (urllib.parse.unquote(url) + " " + (anchor or "")).lower()
    return any(t in s for t in URL_TERMS)


def sitemap_urls(root_url, rp, limit=3000):
    out, todo, seen = [], [], set()
    for sm in (rp.site_maps() or []) + [urllib.parse.urljoin(root_url, "/sitemap.xml")]:
        if sm not in todo: todo.append(sm)
    while todo and len(seen) < 20 and len(out) < limit:
        sm = todo.pop(0)
        if sm in seen: continue
        seen.add(sm)
        try:
            _, _, b = fetch(sm); time.sleep(DELAY)
        except Exception:
            continue
        locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", b.decode("utf-8", "ignore"))
        for loc in locs:
            if loc.endswith(".xml") or "sitemap" in loc.lower(): todo.append(loc)
            else: out.append(loc)
    return out


def crawl(ticker, seeds, max_pages):
    pages, queue, seen = [], [], set()
    host = urllib.parse.urlparse(seeds[0]).netloc
    root = domain_root(host)
    rp = urllib.robotparser.RobotFileParser(); rp.set_url(f"https://{host}/robots.txt")
    try: rp.read()
    except Exception: pass
    allowed = lambda u: rp.can_fetch(UA, u) if rp.default_entry or rp.entries else True
    same_site = lambda u: domain_root(urllib.parse.urlparse(u).netloc or host) == root
    for s in seeds: queue.append((s, "seed", 0))
    for u in sitemap_urls(f"https://{host}/", rp):
        if same_site(u) and relevant(u) and not SKIP.search(u): queue.append((u, "", 1))
    print(f"{ticker}: {len(queue)} candidate URLs (seeds + relevant sitemap entries)", flush=True)
    while queue and len(pages) < max_pages:
        url, anchor, depth = queue.pop(0)
        url = url.split("#")[0]
        if url in seen or SKIP.search(url) or not same_site(url): continue
        seen.add(url)
        if not allowed(url): print(f"  robots.txt disallows {url}"); continue
        try:
            final, ctype, body = fetch(url); time.sleep(DELAY)
        except Exception as e:
            print(f"  skip {url}: {type(e).__name__} {str(e)[:80]}"); continue
        if "html" not in ctype: continue
        p = TextExtractor(final); p.feed(body.decode("utf-8", "ignore"))
        text = p.text()
        if len(text.split()) < 60:
            print(f"  thin page ({len(text.split())} words), likely script-rendered: {final}"); continue
        keep = (depth > 0 or relevant(final, anchor) or anchor == "seed") and not ERROR_PAGE.search(final)
        if final != url and final.split("#")[0] in {p_["url"] for p_ in pages}: keep = False
        if keep:
            pages.append({"url": final, "title": re.sub(r"\s+", " ", p.title).strip(), "text": text})
            print(f"  [{len(pages):>2}] {len(text.split()):>5} words  {final}", flush=True)
        if depth < 2:
            for href, a in p.links:
                if same_site(href) and relevant(href, a) and href.split("#")[0] not in seen:
                    queue.append((href, a.strip()[:80], depth + 1))
    return pages


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ticker", required=True); ap.add_argument("--fy", type=int, required=True)
    ap.add_argument("--max-pages", type=int, default=40); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    now = dt.datetime.now(dt.timezone.utc)
    with db() as conn, conn.cursor() as cur:
        cur.execute("select url from issuer_web_sources where ticker=%s and active order by kind<>'sustainability', url", (a.ticker,))
        seeds = [r[0] for r in cur.fetchall()]
        if not seeds: sys.exit(f"no issuer_web_sources rows for {a.ticker}")
        pages = crawl(a.ticker, seeds, a.max_pages)
        if not pages: sys.exit(f"{a.ticker}: nothing fetched — site may block automated access")
        sha = hashlib.sha256("\n".join(p["url"] + "\n" + p["text"] for p in pages).encode()).hexdigest()
        doc_id = f"{a.ticker}_WEB_{a.fy}_{sha[:8]}"
        print(f"{doc_id}: {len(pages)} pages, {sum(len(p['text'].split()) for p in pages):,} words")
        if a.dry_run: return
        storage_path = None
        if os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SECRET_KEY"):
            try:
                from supabase import create_client
                sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"])
                storage_path = f"{a.ticker}/{doc_id}.json"
                sb.storage.from_("source-docs").upload(storage_path, json.dumps({"retrieved_at": now.isoformat(), "pages": pages}, ensure_ascii=False).encode(),
                                                      {"content-type": "application/json", "upsert": "true"})
            except Exception as e:
                print(f"  snapshot upload skipped: {e}"); storage_path = None
        cur.execute("""insert into documents (doc_id, ticker, doc_type, fiscal_year, language, title, source_url, storage_path, sha256, page_count,
                                              published_date, source_tier)
                       values (%s,%s,'web_snapshot',%s,'id',%s,%s,%s,%s,%s,%s,2) on conflict (doc_id) do nothing""",
                    (doc_id, a.ticker, a.fy, f"Official website snapshot {now:%Y-%m-%d}", seeds[0], storage_path, sha, len(pages), now.date()))
        for i, p in enumerate(pages, start=1):
            body = (p["title"] + "\n" + p["text"]) if p["title"] else p["text"]
            cur.execute("""insert into document_pages (doc_id, page, text, char_count, has_tables, needs_ocr, lang_guess, page_kind, source_url, retrieved_at)
                           values (%s,%s,%s,%s,false,false,'id',%s,%s,%s)
                           on conflict (doc_id, page) do update set text=excluded.text, char_count=excluded.char_count, source_url=excluded.source_url""",
                        (doc_id, i, body, len(body), page_kind(body), p["url"], now))
        conn.commit()
    print(f"ingested {doc_id}")


if __name__ == "__main__":
    main()
