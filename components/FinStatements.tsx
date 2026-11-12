"use client";
import { useState } from "react";

export type FinRow = { statement: string; label: string; fiscal_year: number; value: number };

type Line = [string, string, boolean?, boolean?]; // [source label, display name, subtotal, indent]
const LINES: Record<string, Line[]> = {
  IS: [
    ["Total Revenue", "Revenue", true],
    ["Interest Income", "Interest income", false, true],
    ["Interest Expense", "Interest expense", false, true],
    ["Net Interest Income", "Net interest income", true],
    ["Non Interest Income", "Non-interest income", false, true],
    ["Cost Of Revenue", "Cost of revenue", false, true],
    ["Gross Profit", "Gross profit", true],
    ["Selling General And Administration", "Selling, general and administrative", false, true],
    ["Non Interest Expense", "Non-interest expense", false, true],
    ["Credit Losses Provision", "Provision for credit losses", false, true],
    ["Operating Income", "Operating profit", true],
    ["Pretax Income", "Profit before tax", true],
    ["Tax Provision", "Income tax", false, true],
    ["Net Income", "Net profit", true],
    ["Net Income Common Stockholders", "Attributable to owners of the parent", false, true],
    ["EBITDA", "EBITDA"],
  ],
  BS: [
    ["Cash And Cash Equivalents", "Cash and cash equivalents", false, true],
    ["Receivables", "Receivables", false, true],
    ["Inventory", "Inventories", false, true],
    ["Current Assets", "Total current assets", true],
    ["Gross Loan", "Loans, gross", false, true],
    ["Net Loan", "Loans, net", false, true],
    ["Net PPE", "Property, plant and equipment, net", false, true],
    ["Goodwill And Other Intangible Assets", "Goodwill and intangible assets", false, true],
    ["Total Assets", "Total assets", true],
    ["Current Liabilities", "Total current liabilities", true],
    ["Total Debt", "Total borrowings", false, true],
    ["Total Liabilities Net Minority Interest", "Total liabilities", true],
    ["Stockholders Equity", "Equity attributable to owners of the parent", false, true],
    ["Minority Interest", "Non-controlling interests", false, true],
    ["Total Equity Gross Minority Interest", "Total equity", true],
  ],
  CF: [
    ["Operating Cash Flow", "Net cash from operating activities", true],
    ["Cash Flow From Continuing Operating Activities", "Net cash from operating activities", true],
    ["Capital Expenditure", "Capital expenditure", false, true],
    ["Investing Cash Flow", "Net cash from investing activities", true],
    ["Cash Dividends Paid", "Dividends paid", false, true],
    ["Financing Cash Flow", "Net cash from financing activities", true],
    ["Changes In Cash", "Net change in cash"],
    ["End Cash Position", "Cash at end of year", true],
    ["Free Cash Flow", "Free cash flow"],
  ],
};
const TABS: [string, string][] = [["IS", "Income statement"], ["BS", "Balance sheet"], ["CF", "Cash flow"]];

export default function FinStatements({ rows, years, currency, source, retrieved, symbol }:
  { rows: FinRow[]; years: number[]; currency: string; source: string; retrieved: string; symbol: string }) {
  const [tab, setTab] = useState("IS");
  const [all, setAll] = useState(false);
  const usd = currency === "USD";
  const div = currency === "IDR" ? 1e9 : 1e6;
  const unit = usd ? "USD million" : currency === "IDR" ? "IDR billion" : `${currency} million`;
  const fmt = (v: number | undefined) => {
    if (v == null) return "–";
    const x = v / div;
    const s = Math.abs(x).toLocaleString("en-US", { minimumFractionDigits: usd ? 1 : 0, maximumFractionDigits: usd ? 1 : 0 });
    return x < 0 ? `(${s})` : s;
  };
  const val = (st: string, label: string, y: number) => rows.find((r) => r.statement === st && r.label === label && r.fiscal_year === y)?.value;
  const present = (st: string, label: string) => years.some((y) => val(st, label, y) != null);
  // where the source uses an alternative label for the same line, show only the first one present
  const seen = new Set<string>();
  const curated = LINES[tab].filter(([l, name]) => present(tab, l) && !seen.has(name) && (seen.add(name), true));
  const known = new Set(LINES[tab].map(([l]) => l));
  const extra = [...new Set(rows.filter((r) => r.statement === tab && !known.has(r.label)).map((r) => r.label))].sort();
  return (
    <div className="b-card b-fin">
      <div className="b-fin-head">
        <h3>Financial statements</h3>
        <div className="seg" role="tablist">
          {TABS.map(([k, l]) => (
            <button key={k} type="button" role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => { setTab(k); setAll(false); }}>{l}</button>
          ))}
        </div>
      </div>
      <div className="b-fin-scroll">
        <table>
          <thead>
            <tr><th>{unit}</th>{years.map((y) => <th key={y}>FY{y}</th>)}</tr>
          </thead>
          <tbody>
            {curated.map(([l, name, sub, ind]) => (
              <tr key={l} className={`${sub ? "sub" : ""}${ind ? " ind" : ""}`}>
                <td>{name}</td>{years.map((y) => <td key={y}>{fmt(val(tab, l, y))}</td>)}
              </tr>
            ))}
            {all && extra.map((l) => (
              <tr key={l} className="ext"><td>{l}</td>{years.map((y) => <td key={y}>{fmt(val(tab, l, y))}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="b-fin-foot">
        <span>
          Source: <a href={`https://finance.yahoo.com/quote/${symbol}/financials/`} target="_blank" rel="noopener noreferrer">{source}</a>, retrieved {retrieved}.
          Fiscal years end 31 December. Figures in brackets are negative. Not reviewed by SANARA.
        </span>
        {extra.length > 0 && <button type="button" onClick={() => setAll(!all)}>{all ? "Key lines only" : `All ${curated.length + extra.length} lines`}</button>}
      </div>
    </div>
  );
}
