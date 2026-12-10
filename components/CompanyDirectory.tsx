"use client";
import { useMemo, useState } from "react";
import { Link } from "next-view-transitions";
import Matrix, { type MxInd } from "./Matrix";
import type { CompanyRow } from "@/lib/companies";

const STATE: Record<string, string> = { reviewed: "Reviewed", machine: "Not reviewed", awaiting: "In progress", uncovered: "Not covered" };
type Sort = "default" | "name" | "disclosed";

/** Companies: one filtered list, shown as a table or as the datapoint matrix. */
export default function CompanyDirectory({ rows, inds, initial, pages = [] }: { rows: CompanyRow[]; inds: MxInd[]; initial: number; pages?: string[] }) {
  const [q, setQ] = useState("");
  const [industry, setIndustry] = useState("");
  const [status, setStatus] = useState("all");
  const [view, setView] = useState<"list" | "matrix">("list");
  const [sort, setSort] = useState<Sort>("default");
  const industries = useMemo(() => [...new Set(rows.map((r) => r.industry))].sort(), [rows]);
  const filtered = useMemo(() => {
    const t = q.trim().toLowerCase();
    const out = rows.filter((r) => (!t || r.search.includes(t)) && (!industry || r.industry === industry) &&
      (status === "all" || (status === "reviewed" ? r.state === "reviewed" : r.state === "machine")));
    if (sort === "name") return [...out].sort((a, b) => a.name.localeCompare(b.name));
    if (sort === "disclosed") return [...out].sort((a, b) => b.disclosed - a.disclosed || a.name.localeCompare(b.name));
    return out;
  }, [rows, q, industry, status, sort]);
  const withData = filtered.filter((r) => r.state === "reviewed" || r.state === "machine");

  return (
    <div>
      <div className="cd-bar">
        <div className="row-search">
          <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden><circle cx="9" cy="9" r="6" fill="none" stroke="currentColor" strokeWidth="1.6" /><path d="M13.5 13.5 18 18" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></svg>
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Company name or ticker" aria-label="Company name or ticker" />
        </div>
        <label className="pick">
          <span>Industry</span>
          <select value={industry} onChange={(e) => setIndustry(e.target.value)}>
            <option value="">All industries</option>
            {industries.map((i) => <option key={i} value={i}>{i}</option>)}
          </select>
        </label>
        <div className="seg" role="group" aria-label="Review status">
          {[["all", "All"], ["reviewed", "Reviewed"], ["machine", "Not reviewed"]].map(([k, l]) => (
            <button key={k} type="button" className={status === k ? "on" : ""} aria-pressed={status === k} onClick={() => setStatus(k)}>{l}</button>
          ))}
        </div>
        <div className="seg view" role="group" aria-label="View">
          <button type="button" className={view === "list" ? "on" : ""} aria-pressed={view === "list"} onClick={() => setView("list")}>List</button>
          <button type="button" className={view === "matrix" ? "on" : ""} aria-pressed={view === "matrix"} onClick={() => setView("matrix")}>Matrix</button>
        </div>
      </div>
      <div className="cd-count">{filtered.length} {filtered.length === 1 ? "company" : "companies"}{withData.length !== filtered.length ? ` · ${withData.length} with data` : ""}</div>

      <div hidden={view !== "list"}>
        <div className="b-card cd-list">
          <div className="cd-row head">
            <span />
            <button type="button" className={sort === "name" ? "on" : ""} onClick={() => setSort(sort === "name" ? "default" : "name")}>Company</button>
            <span>Industry</span>
            <button type="button" className={sort === "disclosed" ? "on" : ""} onClick={() => setSort(sort === "disclosed" ? "default" : "disclosed")}>Datapoints disclosed</button>
            <span>Status</span>
            <span />
          </div>
          {filtered.map((r) => {
            const open = r.state !== "uncovered";
            const inner = (
              <>
                <span className="tk">{r.ticker}</span>
                <span className="nm">{r.name}</span>
                <span className="in">{r.industry}</span>
                <span className="ds">
                  {r.state === "reviewed" || r.state === "machine" ? (
                    <>
                      <b>{r.disclosed}</b> of {r.total}
                      <i className={`bar${r.state === "machine" ? " hatch" : ""}`} aria-hidden><i style={{ width: `${(100 * r.disclosed) / Math.max(1, r.total)}%` }} /></i>
                    </>
                  ) : "—"}
                </span>
                <span className={`st st-${r.state}`}>{STATE[r.state]}</span>
                <span className="go" aria-hidden>{open ? "→" : ""}</span>
              </>
            );
            return open
              ? <Link className="cd-row" href={pages.includes(r.ticker) ? `/companies/${r.ticker.toLowerCase()}/` : `/issuers/${r.ticker}/`} key={r.ticker}>{inner}</Link>
              : <div className="cd-row off" key={r.ticker}>{inner}</div>;
          })}
          {filtered.length === 0 && <div className="cd-empty">No company matches these filters.</div>}
        </div>
      </div>

      <div hidden={view !== "matrix"}>
        {withData.length > 0
          ? <Matrix inds={inds} banks={withData} initial={initial} />
          : <div className="b-card cd-empty">No company with data matches these filters.</div>}
      </div>
    </div>
  );
}
