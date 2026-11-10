"""Probe: can this machine fetch an issuer's web pages? Tries a browser UA and the SANARA UA, with cookies, and prints
status, final URL, visible words and the first relevant links.
  python3 -I pipeline/web_probe.py URL [URL ...]"""
import sys, re, urllib.request, http.cookiejar
UAS = {"browser": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
       "sanara": "Mozilla/5.0 (compatible; SANARA-Intelligence/1.0; +https://sanara.ai) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
for u in sys.argv[1:]:
    for name, ua in UAS.items():
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        try:
            r = op.open(urllib.request.Request(u, headers={"User-Agent": ua, "Accept": "text/html,*/*", "Accept-Language": "id-ID,id;q=0.9"}), timeout=25)
            html = r.read().decode("utf-8", "ignore")
            vis = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I); vis = re.sub(r"<[^>]+>", " ", vis); vis = re.sub(r"\s+", " ", vis)
            links = sorted(set(re.findall(r'href="(/[^"#?]{3,80}|https?://[^"#?]*bri\.co\.id[^"#?]{0,80})"', html)))
            rel = [l for l in links if re.search(r"keberlanjutan|sustain|karir|career|esg|csr|tentang|about|green|hijau|human|sdm|talent", l, re.I)]
            pdfs = sorted(set(re.findall(r'href="([^"]+\.pdf)"', html, re.I)))
            print(f"{name:7} {r.status} {r.geturl()}  visible words={len(vis.split())}\n        {vis[:200]}\n        relevant links: {rel[:25]}\n        pdf links: {pdfs[:40]}")
        except Exception as e:
            print(f"{name:7} ERR {type(e).__name__}: {str(e)[:120]}  {u}")
