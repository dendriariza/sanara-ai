import re, json, urllib.request, urllib.error, ssl
from urllib.parse import urljoin, urlparse
D = {"AADI":"adaroindonesia.com","ADMR":"alamtriminerals.id","ADRO":"www.alamtri.com","BUMI":"www.bumiresources.com","BYAN":"www.bayan.com.sg",
     "CUAN":"petrindo.co.id","DOID":"bumainternational.com","DSSA":"dssa.co.id","GEMS":"www.goldenenergymines.com","HRUM":"www.harumenergy.com",
     "INDY":"www.indikaenergy.co.id","ITMG":"www.itmg.co.id","KKGI":"raintbk.com","MBAP":"mitrabaraadiperdana.co.id","MYOH":"www.samindoresources.com",
     "PLN":"web.pln.co.id","PTBA":"www.ptba.co.id","PTRO":"petrosea.com","SMMT":"www.go-eagle.co.id","UNTR":"www.unitedtractors.com"}
UA = {"User-Agent": "Mozilla/5.0 (research; SANARA Intelligence)"}
ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20, context=ctx)
        return r.status, r.geturl(), r.read(400000).decode("utf-8", "ignore")
    except urllib.error.HTTPError as e: return e.code, u, ""
    except Exception as e: return None, u, type(e).__name__
KEY = re.compile(r"karir|career|rekrutmen|recruit|lowongan|vacanc|join-?us|jobs?\b", re.I)
EXT = ["linkedin.com","jobstreet","kalibrr","glints","karirhub","instagram.com","myrobin","indeed"]
out = {}
for t, d in D.items():
    st, final, html = get(f"https://{d}/")
    links = set()
    for m in re.finditer(r'href=["\']([^"\'#]+)["\'][^>]*>(.{0,80}?)</a', html, re.I | re.S):
        href, txt = m.group(1), re.sub("<[^>]+>", "", m.group(2))
        if KEY.search(href) or KEY.search(txt): links.add(urljoin(final, href))
    ext = sorted({e for l in links for e in EXT if e in l})
    pages = {}
    for l in sorted(links)[:4]:
        if any(e in l for e in EXT): continue
        s2, f2, h2 = get(l)
        n = len(re.findall(r"(posisi|position|lowongan|job title|vacancy|apply|lamar)", h2, re.I))
        pages[l] = {"status": s2, "jobWords": n, "ext": sorted({e for e in EXT if e in h2})}
    out[t] = {"home": st, "careerLinks": sorted(links)[:6], "external": ext, "pages": pages}
    print(t, st, "| career links:", len(links), "| external:", ext, "|", {k[-60:]: (v["status"], v["jobWords"], v["ext"]) for k, v in pages.items()}, flush=True)
print("=== Karirhub")
for u in ["https://karirhub.kemnaker.go.id/", "https://karirhub.kemnaker.go.id/robots.txt", "https://karirhub.kemnaker.go.id/lowongan-dalam-negeri/lowongan?keyword=batubara"]:
    st, f, h = get(u); print(u, st, len(h), "|", re.sub(r"\s+", " ", h[:300]) if "robots" in u else re.findall(r"https://[a-z0-9.-]*kemnaker[a-z0-9./-]*api[a-z0-9./-]*", h)[:5])
json.dump(out, open("probe.json", "w"), indent=1)
