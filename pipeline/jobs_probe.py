import re, json, urllib.request, ssl
UA = {"User-Agent": "Mozilla/5.0 (research; SANARA Intelligence)"}
ctx = ssl.create_default_context()
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25, context=ctx); return r.status, r.read(600000).decode("utf-8", "ignore")
    except Exception as e: return getattr(e, "code", None), ""
st, rb = get("https://karirhub.kemnaker.go.id/robots.txt"); print("=== robots", st); print(rb)
for p in ["/llms.txt", "/terms", "/syarat-ketentuan", "/kebijakan-privasi"]:
    st, h = get("https://karirhub.kemnaker.go.id" + p); print("=== " + p, st, len(h), re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", h))[:600])
st, h = get("https://karirhub.kemnaker.go.id/lowongan-dalam-negeri/lowongan?keyword=batubara")
print("=== search page", st, "next data:", "__NEXT_DATA__" in h, "nuxt:", "__NUXT__" in h)
print("api-like strings:", sorted(set(re.findall(r"[\"'](https?://[^\"']*(?:api|graphql)[^\"']*)[\"']", h)))[:10])
print("script srcs:", re.findall(r'<script[^>]+src="([^"]+)"', h)[:8])
for n in ["Bukit Asam", "Indominco", "Petrosea", "United Tractors", "Bayan", "Adaro", "Kaltim Prima"]:
    print(f"  '{n}' on page:", n.lower() in h.lower())
