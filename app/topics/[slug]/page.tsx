import { Link } from "next-view-transitions";
import { notFound } from "next/navigation";
import { BrandPage } from "@/components/Chrome";
import { ChartCard } from "@/components/AnalysisCharts";
import { SETS, setFor } from "@/lib/analysisData";
import { REGIONAL, lensFor, withLabel } from "@/lib/companyPages";
import GreenJobsTopic, { GJ_QUESTION, GJ_SECTIONS } from "@/components/GreenJobsTopic";

type P = { params: Promise<{ slug: string }> };
export function generateStaticParams() { return SETS.map((s) => ({ slug: s.slug })); }
export async function generateMetadata({ params }: P) { const { slug } = await params; return { title: `${setFor(slug)?.name ?? "Topic"} — Topics — Sanara Intelligence` }; }

/** One topic across companies: the comparison charts, the coal regions (Workers and Green Jobs), and which companies are covered. */
export default async function TopicPage({ params }: P) {
  const { slug } = await params; const set = setFor(slug);
  if (!set) notFound();
  const all = Object.values(set.data);
  // comparison charts are the same on every company's analysis: take each once
  const seen = new Set<string>(); const compare = all.flatMap((a) => a.charts).filter((c) => c.id.startsWith("peer_") && !seen.has(c.id) && seen.add(c.id)).map(withLabel)
    .map((c) => ({ ...c, lenses: Object.fromEntries(Object.entries(c.lenses).map(([k, l]) => [k, { reading: l.reading?.includes(":") ? undefined : l.reading }])) }));
  const regions = slug === "workers-green-jobs" ? REGIONAL.districts.filter((d) => d.share != null).slice(0, 25) : [];
  const gj = slug === "workers-green-jobs";
  const sections = gj ? [...GJ_SECTIONS, ["regions", "Coal regions"], ["coverage", "Coverage"], ["definitions", "Definitions"]] : [compare.length ? ["compare", "Compare companies"] : null, regions.length ? ["regions", "Coal regions"] : null, ["coverage", "Coverage"], ["definitions", "Definitions"]].filter(Boolean) as string[][];
  return (
    <BrandPage active="Topics" wide kicker={<><Link href="/topics/">Topics</Link> / {set.industry}</>} title={set.name} lede={gj ? GJ_QUESTION : undefined}
      meta={<>{all.length} {set.subject === "bank" ? "banks" : "companies"}<br /><b>Not reviewed</b></>}>
      <nav className="an-switch" aria-label="Topic sections">{sections.map(([k, n]) => <a key={k} href={`#${k}`}>{n}</a>)}</nav>
      {gj && <GreenJobsTopic compare={compare} />}
      {!gj && compare.length > 0 && <section id="compare">
        <h3 className="ds-h">Compare companies</h3>
        <p className="ds-note" style={{ marginTop: -6 }}>One bar per company whose report prints the figure; companies that do not print it are listed under each chart, never shown as zero.</p>
        <div className="an-charts">{compare.map((c) => <ChartCard key={c.id} c={c} lensKey={lensFor(c)} />)}</div>
      </section>}
      {regions.length > 0 && <section id="regions">
        <h3 className="ds-h">Coal regions: districts that depend most on mining jobs</h3>
        <p className="ds-note" style={{ marginTop: -6 }}><span className="an-label an-label-pending">Context</span> GEM workforce of all operating coal mines in the district, over everyone employed there (BPS Sakernas {REGIONAL.source.bps.employedYear}). Partly modelled, and some mine workers live outside the district: an indication of dependence, not a count of local jobs.</p>
        <div className="b-card" style={{ overflowX: "auto", marginTop: 14 }}>
          <table className="data">
            <thead><tr><th>District</th><th className="num">Coal-mine share of jobs</th><th className="num">Coal-mine workers</th><th className="num">Open unemployment</th><th>Companies with mines there</th></tr></thead>
            <tbody>{regions.map((d) => {
              const cos = [...new Set(d.mines.flatMap((m) => m.companies))].sort();
              return <tr key={d.code}><td>{d.name}<div className="dim">{d.province.charAt(0) + d.province.slice(1).toLowerCase()}</div></td><td className="num">{d.share}%</td><td className="num">{d.gemWorkforce.toLocaleString("en-US")}</td><td className="num">{d.unemploymentRate != null ? `${d.unemploymentRate}%` : <span className="dim">not by district</span>}</td>
                <td>{cos.length ? cos.map((t, i) => <span key={t}>{i > 0 && ", "}<Link href={`/companies/${t.toLowerCase()}/${slug}/`}>{t}</Link></span>) : <span className="dim">none covered here</span>}</td></tr>;
            })}</tbody>
          </table>
        </div>
      </section>}
      <section id="coverage">
        <h3 className="ds-h">Coverage</h3>
        <div className="b-card" style={{ overflowX: "auto" }}>
          <table className="data">
            <thead><tr><th>Company</th><th>Years read</th><th>Updated</th></tr></thead>
            <tbody>{all.map((a) => <tr key={a.company.ticker}><td><Link href={`/companies/${a.company.ticker.toLowerCase()}/${slug}/`}>{a.company.name}</Link> <span className="tk dim">{a.company.ticker}</span></td><td className="dim">{a.years[0]}–{a.years[1]}</td><td className="dim">{a.updated}</td></tr>)}</tbody>
          </table>
        </div>
      </section>
      <section id="definitions">
        <h3 className="ds-h">Definitions</h3>
        <p className="ds-note" style={{ marginTop: -6 }}>Every datapoint’s definition, how reports are read and how each evidence label is decided are on the <Link href="/methodology/">Method</Link> page; the outside data used is described under <Link href="/sources/">Sources</Link>. The full list of datasets and datapoints: <Link href="/datasets/">Datasets</Link>.</p>
      </section>
    </BrandPage>
  );
}
