import { Link } from "next-view-transitions";
import { notFound } from "next/navigation";
import { CheckTable, CompanyShell, TopicSections, TransitionLadder } from "@/components/CompanyParts";
import { allTickers, checksFor, nameOf, topicsOf } from "@/lib/companyPages";
import { txFor } from "@/lib/transition";

type P = { params: Promise<{ ticker: string; tab: string }> };
export function generateStaticParams() {
  return allTickers().flatMap((t) => [...(txFor(t) ? ["transition"] : []), ...topicsOf(t).map((x) => x.set.slug), "checks", "data"].map((tab) => ({ ticker: t.toLowerCase(), tab })));
}
export async function generateMetadata({ params }: P) {
  const { ticker, tab } = await params; const x = topicsOf(ticker).find((y) => y.set.slug === tab);
  return { title: `${x?.set.name ?? (tab === "checks" ? "Checks" : tab === "transition" ? "Transition" : "Documents and data")}: ${nameOf(ticker)} — Sanara Intelligence` };
}

/** A company tab: one topic, the checks, or the documents and data behind them. */
export default async function CompanyTab({ params }: P) {
  const { ticker, tab } = await params; const topics = topicsOf(ticker);
  if (!topics.length && !txFor(ticker)) notFound();
  const topic = topics.find((x) => x.set.slug === tab);
  if (topic) return <CompanyShell ticker={ticker} tab={tab}><TopicSections topic={topic} checks={checksFor(ticker, tab)} /></CompanyShell>;
  if (tab === "transition" && txFor(ticker)) return <CompanyShell ticker={ticker} tab={tab}><TransitionLadder ticker={ticker} /></CompanyShell>;
  if (tab === "checks") {
    return (
      <CompanyShell ticker={ticker} tab={tab}>
        <h3 className="ds-h">Does outside data agree with the report?</h3>
        <p className="ds-note" style={{ marginTop: -6 }}>Every comparison for this company, differences first. A difference with no known cause is the signal worth a reviewer’s time. How each label is decided: <Link href="/methodology/#checks">Method</Link>.</p>
        <CheckTable rows={checksFor(ticker)} showTopic />
      </CompanyShell>
    );
  }
  if (tab === "data") {
    return (
      <CompanyShell ticker={ticker} tab={tab}>
        {topics.map(({ set, an }) => (
          <section key={set.slug}>
            <h3 className="ds-h">{set.name}: documents read</h3>
            <div className="b-card an-held">
              <ul className="an-docs">{an.documents.map((d) => <li key={d.label}>{d.url ? <a href={d.url} target="_blank" rel="noopener noreferrer">{d.label}</a> : d.label}<span>{d.pages} pages read</span></li>)}</ul>
            </div>
            {an.heldBack.length > 0 && <div className="b-card an-held" style={{ marginTop: 14 }}>{an.heldBack.map((h) => <div key={h.item}><h4>{h.item}</h4><p>{h.why}</p></div>)}</div>}
          </section>
        ))}
        <p className="ds-note">Every datapoint with its quote and page: <Link href={`/issuers/${ticker.toUpperCase()}/`}>full datapoint table</Link>. Outside sources used: <Link href="/sources/">Sources</Link>.</p>
      </CompanyShell>
    );
  }
  notFound();
}
