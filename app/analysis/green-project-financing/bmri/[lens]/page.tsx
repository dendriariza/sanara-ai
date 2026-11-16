import { Link } from "next-view-transitions";
import { notFound } from "next/navigation";
import { BrandPage } from "@/components/Chrome";
import { ChartCard, type Chart } from "@/components/AnalysisCharts";
import an from "@/lib/gpf/analysis.json";

const BASE = "/analysis/green-project-financing/bmri";
export function generateStaticParams() { return an.lenses.map((l) => ({ lens: l.key })); }
export async function generateMetadata({ params }: { params: Promise<{ lens: string }> }) {
  const { lens } = await params; const l = an.lenses.find((x) => x.key === lens);
  return { title: `${l?.name ?? "Analysis"}: Green Project Financing — Sanara Intelligence` };
}

/** One lens. The same charts as every other lens, in this lens's order, with this lens's marks drawn on them. */
export default async function LensPage({ params }: { params: Promise<{ lens: string }> }) {
  const { lens } = await params;
  const l = an.lenses.find((x) => x.key === lens);
  if (!l) notFound();
  const charts = an.charts as unknown as Chart[];
  return (
    <BrandPage active="Analysis" wide kicker={<><Link href="/analysis/">Analysis</Link> / Green Project Financing / <Link href={`${BASE}/`}>{an.company.name}</Link></>}
      title={l.name} lede={l.question}
      meta={<>{an.company.name}<br />Years {an.years[0]} to {an.years[1]}<br /><b>Not reviewed</b></>}>
      <nav className="an-switch" aria-label="Lens">
        {an.lenses.map((x) => <Link key={x.key} href={`${BASE}/${x.key}/`} className={x.key === l.key ? "active" : undefined} scroll={false}>{x.name}</Link>)}
      </nav>
      <p className="an-how">Numbered marks on a chart point to the figures this lens reads first; each is explained under the chart. Colour shows the series this lens is about, and the rest are grey. Hover over a point or bar for its value.</p>
      <div className="an-charts">
        {l.charts.map((id) => { const c = charts.find((x) => x.id === id); return c ? <ChartCard key={id} c={c} lensKey={l.key} /> : null; })}
      </div>
      <div className="gp-foot">
        <p>Figures are unreviewed and shown as printed in the bank’s reports, except where a chart is marked as a third-party estimate.</p>
        <div><Link href={`${BASE}/`} className="b-pill">All lenses</Link> <Link href="/analysis/" className="gp-back">All analyses</Link></div>
      </div>
    </BrandPage>
  );
}
