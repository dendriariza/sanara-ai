import { Link } from "next-view-transitions";
import { notFound } from "next/navigation";
import { BrandPage } from "@/components/Chrome";
import { ChartCard } from "@/components/AnalysisCharts";
import { ANALYSIS, analysisFor, baseFor, lensesOf } from "@/lib/gpf/data";

type P = { params: Promise<{ ticker: string; lens: string }> };
export function generateStaticParams() {
  return Object.values(ANALYSIS).flatMap((a) => lensesOf(a).map((l) => ({ ticker: a.company.ticker.toLowerCase(), lens: l.key })));
}
export async function generateMetadata({ params }: P) {
  const { ticker, lens } = await params; const a = analysisFor(ticker); const l = a?.lenses.find((x) => x.key === lens);
  return { title: `${l?.name ?? "Analysis"}: Green Project Financing, ${a?.company.name ?? ""} — Sanara Intelligence` };
}

/** One lens for one company. The same charts as every other lens, in this lens's order, with this lens's marks drawn on them. */
export default async function LensPage({ params }: P) {
  const { ticker, lens } = await params;
  const an = analysisFor(ticker);
  const l = an && lensesOf(an).find((x) => x.key === lens);
  if (!an || !l) notFound();
  const BASE = baseFor(an);
  return (
    <BrandPage active="Analysis" wide kicker={<><Link href="/analysis/">Analysis</Link> / Green Project Financing / <Link href={`${BASE}/`}>{an.company.name}</Link></>}
      title={l.name} lede={l.question}
      meta={<>{an.company.name}<br />Years {an.years[0]} to {an.years[1]}<br /><b>Not reviewed</b></>}>
      <nav className="an-switch" aria-label="Lens">
        {lensesOf(an).map((x) => <Link key={x.key} href={`${BASE}/${x.key}/`} className={x.key === l.key ? "active" : undefined} scroll={false}>{x.name}</Link>)}
      </nav>
      <p className="an-how">Numbered marks on a chart point to the figures this lens reads first; each is explained under the chart. Colour shows the series this lens is about, and the rest are grey. Hover over a point or bar for its value.</p>
      <div className="an-charts">
        {l.charts.map((id) => { const c = an.charts.find((x) => x.id === id); return c ? <ChartCard key={id} c={c} lensKey={l.key} /> : null; })}
      </div>
      <div className="gp-foot">
        <p>Figures are unreviewed and shown as printed in the bank’s reports, except where a chart is marked as a third-party estimate.</p>
        <div><Link href={`${BASE}/`} className="b-pill">All lenses</Link> <Link href="/analysis/" className="gp-back">All analyses</Link></div>
      </div>
    </BrandPage>
  );
}
