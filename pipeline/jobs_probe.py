import re, urllib.request, ssl
UA = {"User-Agent": "Mozilla/5.0 (research; SANARA Intelligence)"}
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25, context=ssl.create_default_context()); return r.status, r.read(3000000).decode("utf-8", "ignore")
    except Exception as e: return getattr(e, "code", None), ""
st, t = get("https://karirhub.kemnaker.go.id/llms.txt"); print("=== llms.txt"); print(t)
st, sm = get("https://karirhub.kemnaker.go.id/sitemap.xml"); locs = re.findall(r"<loc>([^<]+)</loc>", sm)
print("=== sitemap", st, len(locs), "entries; sample:", locs[:8])
subs = [l for l in locs if l.endswith(".xml")]
job = [l for l in locs if re.search(r"lowongan|job|vacanc", l, re.I) and not l.endswith(".xml")]
for s in subs[:6]:
    st, x = get(s); ls = re.findall(r"<loc>([^<]+)</loc>", x); print("  sub", s, st, len(ls), ls[:3]); job += [l for l in ls if re.search(r"lowongan|job", l, re.I)]
print("job-like urls:", len(job), job[:5])
for u in job[:3]:
    st, h = get(u); txt = re.sub(r"\s+", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", h, flags=re.S))
    print("--- detail", u, st, "| ld+json JobPosting:", "JobPosting" in h, "|", txt[:500])
