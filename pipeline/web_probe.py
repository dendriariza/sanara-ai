"""Probe: can this machine fetch an issuer's web pages? Prints status, bytes and whether real text came back.
  python3 -I pipeline/web_probe.py URL [URL ...]"""
import sys, re, urllib.request
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
for u in sys.argv[1:]:
    try:
        req = urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "text/html,*/*", "Accept-Language": "id-ID,id;q=0.9,en;q=0.8"})
        with urllib.request.urlopen(req, timeout=25) as r:
            b = r.read(); txt = re.sub(r"<[^>]+>", " ", b.decode("utf-8", "ignore")); txt = re.sub(r"\s+", " ", txt)
            print(f"{r.status} {len(b):>8}B  words={len(txt.split()):>6}  {u}\n    {txt[:160]}")
    except Exception as e:
        print(f"ERR {type(e).__name__}: {e}  {u}")
