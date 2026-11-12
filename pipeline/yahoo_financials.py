"""Pull annual financials from Yahoo Finance into company_financials (internal use; source and retrieval date kept).

  python3 pipeline/yahoo_financials.py               all GJ-PILOT and COAL-PILOT issuers
  python3 pipeline/yahoo_financials.py BBRI PTBA      selected tickers
Items: revenue, net_income, total_assets, equity (annual, up to 5 years); market_cap and employees (latest, stamped
with the current year). Yahoo field names are kept in source_label so the mapping can be audited.
"""
import os, sys, time, datetime as dt, math
sys.path.insert(0, os.path.dirname(__file__))
import yfinance as yf
from common import db  # noqa: E402

FIELDS = {"revenue": ["Total Revenue", "Operating Revenue"], "net_income": ["Net Income Common Stockholders", "Net Income"],
          "total_assets": ["Total Assets"], "equity": ["Stockholders Equity", "Common Stock Equity", "Total Equity Gross Minority Interest"]}

def first(df, labels):
    for l in labels:
        if df is not None and not df.empty and l in df.index: return l, df.loc[l]
    return None, None

def main():
    with db() as conn, conn.cursor() as cur:
        if len(sys.argv) > 1: tickers = [t.upper() for t in sys.argv[1:]]
        else:
            cur.execute("select ticker from issuers where universe_tag && array['GJ-PILOT','COAL-PILOT'] order by ticker")
            tickers = [r[0] for r in cur.fetchall()]
        ok, missing = 0, []
        for t in tickers:
            sym = f"{t}.JK"
            try:
                k = yf.Ticker(sym); info = k.info or {}
                cur_code = info.get("financialCurrency") or info.get("currency")
                inc, bal = k.income_stmt, k.balance_sheet
                rows = []
                for item, labels in FIELDS.items():
                    df = inc if item in ("revenue", "net_income") else bal
                    label, series = first(df, labels)
                    if series is None: continue
                    for col, v in series.items():
                        if v is None or (isinstance(v, float) and math.isnan(v)): continue
                        rows.append((t, col.year, item, float(v), cur_code, col.date(), sym, label))
                # full statements, every line the source provides (item = 'IS:Total Revenue' etc.)
                full = []
                for st, df in (("IS", inc), ("BS", bal), ("CF", k.cashflow)):
                    if df is None or df.empty: continue
                    for label in df.index:
                        for col, v in df.loc[label].items():
                            if v is None or (isinstance(v, float) and math.isnan(v)): continue
                            full.append((t, col.year, f"{st}:{label}", float(v), cur_code, col.date(), sym, str(label), st))
                if full:
                    cur.executemany("""insert into company_financials (ticker, fiscal_year, item, value, currency, period_end, source, source_symbol, source_label, statement)
                                       values (%s,%s,%s,%s,%s,%s,'yahoo_finance',%s,%s,%s)
                                       on conflict (ticker, fiscal_year, item, source) do update set value=excluded.value, currency=excluded.currency,
                                         period_end=excluded.period_end, statement=excluded.statement, retrieved_at=now()""", full)
                yr = dt.date.today().year
                if info.get("marketCap"): rows.append((t, yr, "market_cap", float(info["marketCap"]), info.get("currency"), None, sym, "marketCap"))
                if info.get("fullTimeEmployees"): rows.append((t, yr, "employees", float(info["fullTimeEmployees"]), None, None, sym, "fullTimeEmployees"))
                if not rows: missing.append(t); print(f"{t}: nothing on Yahoo"); continue
                cur.executemany("""insert into company_financials (ticker, fiscal_year, item, value, currency, period_end, source, source_symbol, source_label)
                                   values (%s,%s,%s,%s,%s,%s,'yahoo_finance',%s,%s)
                                   on conflict (ticker, fiscal_year, item, source) do update set value=excluded.value, currency=excluded.currency,
                                     period_end=excluded.period_end, source_label=excluded.source_label, retrieved_at=now()""", rows)
                conn.commit(); ok += 1
                yrs = sorted({r[1] for r in rows if r[2] == "revenue"})
                print(f"{t}: {len(rows)} values, currency {cur_code}, revenue years {yrs}")
            except Exception as e:
                missing.append(t); print(f"{t}: FAILED {type(e).__name__}: {e}")
            time.sleep(1.5)
        print(f"done: {ok} companies stored; missing: {missing}")

if __name__ == "__main__":
    main()
