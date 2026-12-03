import { Link } from "next-view-transitions";
import type { ReactNode } from "react";
import { BrandPage } from "@/components/Chrome";
import { ChartCard } from "@/components/AnalysisCharts";
import { LABEL, lensFor, nameOf, sectionOf, topicsOf, withLabel, type Check, type Topic } from "@/lib/companyPages";

/** The shell every company tab shares: the existing page head, with the company's tabs in the existing switch style. */
export function CompanyShell({ ticker, tab, children }: { ticker: string; tab: string; children: ReactNode }) {
  const t = ticker.toLowerCase(); const topics = topicsOf(ticker); const an = topics[0]?.an;
  const tabs = [{ key: "", name: "Overview" }, ...topics.map((x) => ({ key: x.set.slug, name: x.set.name })), { key: "checks", name: "Checks" }, { key: "data", name: "Documents and data" }];
  return (
    <BrandPage active="Companies" wide kicker={<><Link href="/companies/">Companies</Link> / {an?.company.industry ?? topics[0]?.set.industry ?? ""}</>}
      title={<>{nameOf(ticker)} <span className="b-em" style={{ color: "var(--lime)" }}>{ticker.toUpperCase()}</span></>}
      meta={an ? <>Years {Math.min(...topics.map((x) => x.an.years[0]))} to {Math.max(...topics.map((x) => x.an.years[1]))}<br />Updated {an.updated}<br /><b>Not reviewed</b></> : undefined}>
      <nav className="an-switch" aria-label="Company sections">
        {tabs.map((x) => <Link key={x.key} href={`/companies/${t}/${x.key ? x.key + "/" : ""}`} className={x.key === tab ? "active" : undefined} scroll={false}>{x.name}</Link>)}
      </nav>
      <p className="an-banner"><b>Not reviewed.</b> Figures were read from the company’s published reports by a pilot pipeline and have not yet been checked by a reviewer. Each figure carries one label: <b>Reported</b> (the company’s report, with its page), <b>Checked</b> or <b>Differs</b> (compared with a source that is not the company), <b>Outside estimate</b> (independent, not like for like) or <b>Context</b> (not about the company). This is not a rating and not investment advice.</p>
      {children}
    </BrandPage>
  );
}

const n = (v: number | null | undefined, unit?: string) => v == null ? "—" : unit === "Mt" ? `${v.toLocaleString("en-US", { maximumFractionDigits: 2 })} Mt` : v.toLocaleString("en-US", { maximumFractionDigits: 0 }) + (unit === "tCO2e" ? " tCO₂e" : "");

/** Report against outside source, one row per comparison, in the site's data-table style. */
export function CheckTable({ rows, showTopic }: { rows: Check[]; showTopic?: boolean }) {
  if (!rows.length) return <p className="ds-note">No outside comparison applies to this topic yet.</p>;
  return (
    <div className="b-card" style={{ overflowX: "auto" }}>
      <table className="data">
        <thead><tr><th>What is compared</th><th>Year</th><th className="num">Report</th><th className="num">Outside source</th><th>Result</th><th>Why</th></tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              <td>{r.item}{showTopic && <div className="dim">{r.topic === "climate-emissions" ? "Climate and emissions" : "Workers and green jobs"}</div>}</td>
              <td className="dim">{r.year ?? "—"}</td>
              <td className="num">{n(r.report, r.unit)}{r.reportRef && <div className="dim">{r.reportRef}</div>}</td>
              <td className="num">{n(r.outside, r.unit)}{r.outsideBasis && <div className="dim">{r.outsideBasis}</div>}</td>
              <td><span className={`an-label an-label-${r.label}`}>{LABEL[r.label]}</span>{r.gap != null && r.label !== "pending" && <div className="dim">{r.gap > 0 ? "+" : ""}{r.gap}%</div>}</td>
              <td className="dim">{r.reason ?? (r.label === "checked" ? "Within the threshold" : "Cause not known: worth a reviewer’s look")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** One topic for one company: what the report says, whether outside data agrees, what it means locally. */
export function TopicSections({ topic, checks }: { topic: Topic; checks: Check[] }) {
  const charts = topic.an.charts.map(withLabel);
  const part = (s: string) => charts.filter((c) => sectionOf(c) === s);
  const block = (k: string, title: string, lede: string, body: ReactNode) => (
    <section key={k}>
      <h3 className="ds-h">{title}</h3>
      <p className="ds-note" style={{ marginTop: -6 }}>{lede}</p>
      {body}
    </section>
  );
  const grid = (cs: typeof charts) => <div className="an-charts">{cs.map((c) => <ChartCard key={c.id} c={c} lensKey={lensFor(c)} />)}</div>;
  return (
    <>
      <div className="an-tiles">
        {topic.an.headline.map((h) => <div className="an-tile" key={h.label}><span>{h.label}</span><b>{h.value}</b><small>{h.note}</small></div>)}
      </div>
      {block("report", "1. What the report says", "Figures as the company prints them, each chart linked to the pages it comes from.", grid(part("report")))}
      {block("outside", "2. Does outside data agree?", "Each disclosure set against a source that does not come from the company. Thresholds are on the Method page.",
        <>{part("outside").length > 0 && grid(part("outside"))}<div style={{ marginTop: 18 }}><CheckTable rows={checks} /></div></>)}
      {part("local").length > 0 && block("local", "3. What it means locally", "Where the company’s mines are and how much of each district’s work coal accounts for. Context, not a measure of the company.", grid(part("local")))}
    </>
  );
}
