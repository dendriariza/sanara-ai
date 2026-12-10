"""Read-only: load Karirhub's public listing page like a visitor, use its search box, count results. Polite pacing."""
import asyncio, re
from playwright.async_api import async_playwright
NAMES = ["tambang", "batubara", "Bukit Asam", "Petrosea", "United Tractors", "Pamapersada", "Kaltim Prima Coal", "Adaro", "Indominco", "PLN"]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(user_agent="Mozilla/5.0 (research; SANARA Intelligence)"); pg.set_default_timeout(30000)
        calls = []
        pg.on("response", lambda r: calls.append(f"{r.status} {r.url[:110]}") if "kemnaker" in r.url and r.request.resource_type in ("xhr", "fetch") else None)
        await pg.goto("https://karirhub.kemnaker.go.id/lowongan-dalam-negeri/lowongan", wait_until="domcontentloaded", timeout=45000)
        await pg.wait_for_timeout(10000)
        body = re.sub(r"\s+", " ", await pg.inner_text("body"))
        print("=== plain listing page:", body[:1200], flush=True)
        print("=== data calls seen:", calls[:8], flush=True)
        inputs = await pg.locator("input").evaluate_all("els => els.map(e => [e.type, e.name, e.placeholder])")
        print("=== inputs:", inputs[:8], flush=True)
        box = pg.locator("input[type=search], input[placeholder*='ari' i], input[placeholder*='osisi' i], input[type=text]").first
        for n in NAMES:
            try:
                calls.clear(); await box.fill(n); await box.press("Enter"); await pg.wait_for_timeout(7000)
                txt = re.sub(r"\s+", " ", await pg.inner_text("body"))
                none = "Lowongan tidak tersedia" in txt
                print(f"=== '{n}': {'no results' if none else 'results'} | url {pg.url[-70:]} | calls {calls[:2]} | {txt[300:700] if not none else ''}", flush=True)
            except Exception as e: print(f"=== '{n}': error {type(e).__name__} {str(e)[:120]}", flush=True)
            await asyncio.sleep(3)
        await b.close()
asyncio.run(main())
