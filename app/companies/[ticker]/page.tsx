import { Link } from "next-view-transitions";
import { notFound } from "next/navigation";
import { CompanyShell, TransitionScore } from "@/components/CompanyParts";
import { txFor } from "@/lib/transition";
import { allTickers, checksFor, nameOf, topicsOf, LABEL } from "@/lib/companyPages";

type P = { params: Promise<{ ticker: string }> };
export function generateStaticParams() { return allTickers().map((t) => ({ ticker: t.toLowerCase() })); }
export async function generateMetadata({ params }: P) { const { ticker } = await params; return { title: `${nameOf(ticker)} — Companies — Sanara Intelligence` }; }

/** Company overview: the headline figures of every topic, and what the outside checks found. */
export default async function CompanyOverview({ params }: P) {
  const { ticker } = await params; const topics = topicsOf(ticker);
  if (!topics.length && !txFor(ticker)) notFound();
  const t = ticker.toLowerCase(); const checks = checksFor(ticker);
  const count = (k: string) => checks.filter((c) => c.label === k).length;
  return (
    <CompanyShell ticker={ticker} tab="">
      {txFor(ticker) && <section>
        <h3 className="ds-h">Is it moving away from coal?</h3>
        <p className="ds-note" style={{ marginTop: -6 }}>How many of each stage’s datapoints the company’s own report gives. Open a stage for the figures and pages.</p>
        <TransitionScore ticker={ticker} />
      </section>}
      {topics.map(({ set, an }) => (
        <section key={set.slug}>
          <h3 className="ds-h">{set.name}</h3>
          <div className="an-tiles">
            {an.headline.map((h) => <Link href={`/companies/${t}/${set.slug}/`} className="an-tile" key={h.label}><span>{h.label}</span><b>{h.value}</b><small>{h.note}</small></Link>)}
          </div>
        </section>
      ))}
      {checks.length > 0 && <>
        <h3 className="ds-h">Does outside data agree?</h3>
        <div className="an-tiles">
          {(["differs", "checked", "outside_estimate", "pending"] as const).map((k) => (
            <Link href={`/companies/${t}/checks/`} className="an-tile" key={k}><span>{LABEL[k]}</span><b>{count(k)}</b><small>{k === "differs" ? "comparisons that do not agree" : k === "checked" ? "agree with an outside source" : k === "outside_estimate" ? "independent figures, not like for like" : "designed, data not in yet"}</small></Link>
          ))}
        </div>
      </>}
    </CompanyShell>
  );
}
