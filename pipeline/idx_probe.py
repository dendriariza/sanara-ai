"""Probe: can the GitHub runner read IDX financial-report filings (XBRL instance / Excel) for a ticker? Writes nothing."""
import io, json, sys, zipfile, re
import requests
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
     "Accept": "application/json, text/plain, */*", "Accept-Language": "id-ID,id;q=0.9,en;q=0.8",
     "Referer": "https://www.idx.co.id/id/perusahaan-tercatat/laporan-keuangan-dan-tahunan/"}
s = requests.Session(); s.headers.update(H)
try:
    r = s.get("https://www.idx.co.id/id/perusahaan-tercatat/laporan-keuangan-dan-tahunan/", timeout=30)
    print("landing page:", r.status_code, len(r.content), "bytes", "cloudflare" if "cf-" in str(r.headers).lower() else "")
except Exception as e: print("landing FAILED", e)
for t in sys.argv[1:] or ["BBRI"]:
    url = (f"https://www.idx.co.id/primary/ListedCompany/GetFinancialReport?indexFrom=0&pageSize=12&year=2025"
           f"&reportType=rdf&EmitenType=s&periode=audit&kodeEmiten={t}&SortColumn=KodeEmiten&SortOrder=asc")
    try:
        r = s.get(url, timeout=30)
        print(f"== {t}: API {r.status_code}, {len(r.content)} bytes, type {r.headers.get('content-type')}")
        if r.status_code != 200: print("  body:", r.text[:200].replace("\n", " ")); continue
        d = r.json(); res = d.get("Results") or []
        print("  results:", len(res))
        for item in res[:1]:
            atts = item.get("Attachments") or []
            for a in atts: print("   -", a.get("File_Name"), a.get("File_Type"), a.get("File_Size"))
            for a in atts:
                fn = a.get("File_Name", "")
                if fn.lower() == "instance.zip" or fn.lower().endswith(".xlsx"):
                    path = a.get("File_Path"); full = "https://www.idx.co.id" + path if path.startswith("/") else path
                    rr = s.get(full, timeout=60)
                    print(f"  download {fn}: {rr.status_code}, {len(rr.content)} bytes")
                    if rr.status_code == 200 and fn.lower() == "instance.zip":
                        z = zipfile.ZipFile(io.BytesIO(rr.content)); print("   zip:", z.namelist())
                        x = z.read([n for n in z.namelist() if n.endswith((".xbrl", ".xml"))][0]).decode("utf8", "ignore")
                        facts = re.findall(r"<(idx-cor:[A-Za-z]+)[^>]*contextRef=\"([^\"]+)\"[^>]*>([^<]{1,30})<", x)
                        print("   facts:", len(facts))
                        for name in ["idx-cor:Assets", "idx-cor:Equity", "idx-cor:ProfitLoss", "idx-cor:SalesAndRevenue", "idx-cor:InterestIncome",
                                     "idx-cor:LoansReceivedGross", "idx-cor:EmployeeBenefitsExpenses", "idx-cor:SalariesAndAllowances"]:
                            v = [(c, val) for n, c, val in facts if n == name][:3]
                            if v: print("   ", name, v)
                        names = sorted({n for n, _, _ in facts}); print("   sample elements:", names[:25])
    except Exception as e:
        print(f"== {t}: FAILED {type(e).__name__}: {e}")
