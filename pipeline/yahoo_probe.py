"""Probe: can the GitHub runner read Yahoo Finance for IDX tickers? Prints what is available; writes nothing."""
import sys
import yfinance as yf
for t in sys.argv[1:] or ["BBRI.JK", "PTBA.JK"]:
    try:
        k = yf.Ticker(t)
        info = k.info or {}
        print(f"== {t}: {info.get('longName')} | mcap {info.get('marketCap')} | employees {info.get('fullTimeEmployees')} | currency {info.get('financialCurrency')}")
        inc, bal = k.income_stmt, k.balance_sheet
        print("  income years:", [str(c)[:10] for c in inc.columns])
        for row in ["Total Revenue", "Operating Revenue", "Net Income", "Interest Income"]:
            if row in inc.index: print(f"  {row}: {list(inc.loc[row].values)[:4]}")
        print("  balance years:", [str(c)[:10] for c in bal.columns])
        for row in ["Total Assets", "Stockholders Equity", "Net Loan", "Gross Loan"]:
            if row in bal.index: print(f"  {row}: {list(bal.loc[row].values)[:4]}")
        print("  income rows:", len(inc.index), "| balance rows:", len(bal.index))
    except Exception as e:
        print(f"== {t}: FAILED {type(e).__name__}: {e}")
