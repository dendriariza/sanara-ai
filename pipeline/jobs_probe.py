"""Read-only: render Karirhub's public search page like a visitor and count listings per company name. Slow and polite (one search
every few seconds), as Karirhub's AI-agent guidance asks."""
import asyncio, re
from playwright.async_api import async_playwright
NAMES = {"AADI": "Adaro Indonesia", "ADRO": "Alamtri", "ADMR": "Alamtri Minerals", "BUMI": "Kaltim Prima Coal", "BUMI2": "Arutmin",
         "BYAN": "Bayan", "CUAN": "Petrindo", "DOID": "Bukit Makmur", "DSSA": "Golden Energy", "GEMS": "Borneo Indobara", "HRUM": "Harum Energy",
         "INDY": "Indika", "ITMG": "Indo Tambangraya", "ITMG2": "Indominco", "KKGI": "Resource Alam", "MBAP": "Mitrabara", "MYOH": "Samindo",
         "PLN": "PLN", "PTBA": "Bukit Asam", "PTRO": "Petrosea", "SMMT": "Golden Eagle", "UNTR": "United Tractors", "UNTR2": "Pamapersada"}
async def main():
    async with async_playwright() as p:
        print("launching", flush=True); b = await p.chromium.launch(); pg = await b.new_page(user_agent="Mozilla/5.0 (research; SANARA Intelligence)"); pg.set_default_timeout(30000); print("browser up", flush=True)
        await pg.goto("https://karirhub.kemnaker.go.id/lowongan-dalam-negeri/lowongan?keyword=tambang", wait_until="domcontentloaded", timeout=45000)
        await pg.wait_for_timeout(8000)
        body = await pg.inner_text("body"); print("=== sample search 'tambang':", re.sub(r"\s+", " ", body)[:1500], flush=True)
        for t, n in NAMES.items():
            try:
                await pg.goto(f"https://karirhub.kemnaker.go.id/lowongan-dalam-negeri/lowongan?keyword={n.replace(' ', '%20')}", wait_until="domcontentloaded", timeout=45000)
                await pg.wait_for_timeout(6000)
                txt = await pg.inner_text("body")
                total = re.search(r"([\d.,]+)\s*(lowongan|hasil|pekerjaan)", txt, re.I)
                hits = len(re.findall(re.escape(n), txt, re.I))
                print(f"{t:6s} '{n}': mentions on page {hits}, count text {total.group(0) if total else '-'}", flush=True)
            except Exception as e: print(t, "error", type(e).__name__)
            await asyncio.sleep(3)
        await b.close()
asyncio.run(main())
