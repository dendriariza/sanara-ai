"use client";
import { useMemo, useState } from "react";
import { Link } from "next-view-transitions";
import type { AnalysisEntry } from "@/lib/analyses";

/** Analysis: pick a dataset and a company first. Each row opens that company's overview and lenses. */
export default function AnalysisIndex({ rows }: { rows: AnalysisEntry[] }) {
  const [q, setQ] = useState("");
  const [dataset, setDataset] = useState("");
  const [industry, setIndustry] = useState("");
  const datasets = useMemo(() => [...new Set(rows.map((r) => r.dataset))].sort(), [rows]);
  const industries = useMemo(() => [...new Set(rows.map((r) => r.industry))].sort(), [rows]);
  const filtered = useMemo(() => {
    const t = q.trim().toLowerCase();
    return rows.filter((r) => (!t || r.search.includes(t)) && (!dataset || r.dataset === dataset) && (!industry || r.industry === industry));
  }, [rows, q, dataset, industry]);

  return (
    <div>
      <div className="cd-bar">
        <div className="row-search">
          <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden><circle cx="9" cy="9" r="6" fill="none" stroke="currentColor" strokeWidth="1.6" /><path d="M13.5 13.5 18 18" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></svg>
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Company name or ticker" aria-label="Company name or ticker" />
        </div>
        <label className="pick">
          <span>Dataset</span>
          <select value={dataset} onChange={(e) => setDataset(e.target.value)}>
            <option value="">All datasets</option>
            {datasets.map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
        </label>
        <label className="pick">
          <span>Industry</span>
          <select value={industry} onChange={(e) => setIndustry(e.target.value)}>
            <option value="">All industries</option>
            {industries.map((i) => <option key={i} value={i}>{i}</option>)}
          </select>
        </label>
      </div>
      <div className="cd-count">{filtered.length} {filtered.length === 1 ? "analysis" : "analyses"}</div>
      <div className="b-card cd-list ax-list">
        <div className="cd-row head"><span /><span>Company</span><span>Dataset</span><span>Coverage</span><span>Status</span><span /></div>
        {filtered.map((r) => (
          <Link className="cd-row" href={r.href} key={r.href}>
            <span className="tk">{r.ticker}</span>
            <span className="nm">{r.company}<small>{r.industry}</small></span>
            <span className="in">{r.dataset}</span>
            <span className="ds">{r.years} · {r.lenses} lenses, {r.charts} charts</span>
            <span className={`st st-${r.state}`}>{r.state === "reviewed" ? "Reviewed" : "Not reviewed"}</span>
            <span className="go" aria-hidden>→</span>
          </Link>
        ))}
        {!filtered.length && <div className="cd-empty">No analysis matches these filters.</div>}
      </div>
    </div>
  );
}
