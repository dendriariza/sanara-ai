import { Link } from "next-view-transitions";
import { notFound } from "next/navigation";
import { BrandPage } from "@/components/Chrome";
import { ChartCard } from "@/components/AnalysisCharts";
import { SETS, setFor, analysisFor, baseFor, lensesOf } from "@/lib/analysisData";

type P = { params: Promise<{ dataset: string; ticker: string; lens: string }> };
export function generateStaticParams() {
  return SETS.flatMap((s) => Object.values(s.data).flatMap((a) => lensesOf(a).map((l) => ({ dataset: s.slug, ticker: a.company.ticker.toLowerCase(), lens: l.key }))));
}
export async function generateMetadata({ params }: P) {
  const { dataset, ticker, lens } = await params; const a = analysisFor(dataset, ticker); const l = a?.lenses.find((x) => x.key === lens);
  return { title: `${l?.name ?? "Analysis"}: ${setFor(dataset)?.name ?? ""}, ${a?.company.name ?? ""} — Sanara Intelligence` };
}

/** One lens for one company. The same charts as every other lens, in this lens's order, with this lens's marks drawn on them. */
export default async function LensPage({ params }: P) {
  const { dataset, ticker, lens } = await params;
  const set = setFor(dataset); const an = analysisFor(dataset, ticker);
  const l = an && lensesOf(an).find((x) => x.key === lens);
  if (!set || !an || !l) notFound();
  const BASE = baseFor(dataset, an);
  const estimate = an.charts.some((c) => c.badge && c.badge !== "Calculated");
  const calculated = an.charts.some((c) => c.badge === "Calculated");
  return (
    <BrandPage active="Analysis" wide kicker={<><Link href="/analysis/">Analysis</Link> / {set.name} / <Link href={`${BASE}/`}>{an.company.name}</Link></>}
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
        <p>Figures are unreviewed and shown as printed in the {set.subject}’s reports{estimate ? ", except where a chart is marked as an estimate" : calculated ? ", except where a chart is marked as calculated" : ""}.</p>
        <div><Link href={`${BASE}/`} className="b-pill">All lenses</Link> <Link href="/analysis/" className="gp-back">All analyses</Link></div>
      </div>
    </BrandPage>
  );
}
