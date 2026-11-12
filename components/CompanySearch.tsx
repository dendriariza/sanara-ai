"use client";
import { useState } from "react";
import { Link } from "next-view-transitions";

/** Home page search: type a ticker or name, go straight to the company. */
export default function CompanySearch({ items }: { items: { ticker: string; name: string; industry: string; search: string }[] }) {
  const [q, setQ] = useState("");
  const t = q.trim().toLowerCase();
  const hits = t ? items.filter((i) => i.search.includes(t)).slice(0, 6) : [];
  return (
    <div className="h-search">
      <div className="box">
        <svg viewBox="0 0 20 20" width="18" height="18" aria-hidden><circle cx="9" cy="9" r="6" fill="none" stroke="currentColor" strokeWidth="1.6" /><path d="M13.5 13.5 18 18" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></svg>
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find a company by name or ticker" aria-label="Find a company" />
      </div>
      {t && (
        <div className="hits">
          {hits.length ? hits.map((h) => (
            <Link key={h.ticker} href={`/issuers/${h.ticker}/`}><b>{h.ticker}</b><span>{h.name}</span><em>{h.industry}</em></Link>
          )) : <div className="none">No company found. <Link href="/companies/">Browse all companies</Link></div>}
        </div>
      )}
    </div>
  );
}
