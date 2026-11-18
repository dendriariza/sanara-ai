import { Link } from "next-view-transitions";
import { notFound, redirect } from "next/navigation";
import { BrandPage } from "@/components/Chrome";
import { SETS, setFor, analysisFor, baseFor, lensesOf } from "@/lib/analysisData";

type P = { params: Promise<{ dataset: string; ticker: string }> };
/** Before analyses were listed by company, the lens pages lived one level up; those addresses are still answered here. */
const OLD_LENSES = ["lending", "funding", "sustainability", "disclosure"];
export function generateStaticParams() {
  return [...SETS.flatMap((s) => Object.keys(s.data).map((t) => ({ dataset: s.slug, ticker: t.toLowerCase() }))), ...OLD_LENSES.map((ticker) => ({ dataset: "green-project-financing", ticker }))];
}
export async function generateMetadata({ params }: P) {
  const { dataset, ticker } = await params; const a = analysisFor(dataset, ticker);
  return { title: `${setFor(dataset)?.name ?? "Analysis"}: ${a?.company.name ?? "Analysis"} — Analysis — Sanara Intelligence` };
}

/** One company's analysis: headline figures and the lenses its charts can be read through. */
export default async function AnalysisOverview({ params }: P) {
  const { dataset, ticker } = await params;
  if (dataset === "green-project-financing" && OLD_LENSES.includes(ticker)) redirect(`/analysis/green-project-financing/bmri/${ticker}/`);
  const set = setFor(dataset); const an = analysisFor(dataset, ticker);
  if (!set || !an) notFound();
  const BASE = baseFor(dataset, an);
  return (
    <BrandPage active="Analysis" wide kicker={<><Link href="/analysis/">Analysis</Link> / {set.name} / {an.company.name}</>}
      title={<>{["", "One way", "Two ways", "Three ways", "Four ways"][lensesOf(an).length] ?? "Ways"} to <span className="b-em" style={{ color: "var(--lime)" }}>read</span> the same figures</>}
      lede={`The charts are the same for every reader. Each lens marks the figures a ${lensesOf(an).map((l) => (l.key === "disclosure" ? "disclosure" : l.name.toLowerCase())).join(", ").replace(/, ([^,]*)$/, " or $1")} reader would point to.`}
      meta={<>{set.name}<br /><b>{an.company.name}</b><br />Years {an.years[0]} to {an.years[1]}<br />Updated {an.updated}</>}>

      <p className="an-banner" data-reveal><b>Not reviewed.</b> These figures were read from the {set.subject}’s published reports by a pilot pipeline and have not yet been checked by a reviewer. Every chart links to the pages its figures come from. This is a description of what the reports print, not a rating and not investment advice.</p>

      <div className="an-tiles" data-reveal="stagger">
        {an.headline.filter((h) => lensesOf(an).some((l) => l.key === h.lens)).map((h) => (
          <Link href={`${BASE}/${h.lens}/`} className="an-tile" key={h.label}>
            <span>{h.label}</span><b>{h.value}</b><small>{h.note}</small>
          </Link>
        ))}
      </div>

      <h3 className="ds-h" data-reveal>Choose a lens</h3>
      <div className="ds-grid an-lenses" data-reveal="stagger">
        {lensesOf(an).map((l) => (
          <Link className="ds-card" href={`${BASE}/${l.key}/`} key={l.key}>
            <div className="k"><span>Lens</span><em>{l.charts.length} charts</em></div>
            <h3>{l.name}</h3>
            <p>{l.question}</p>
            <div className="more">Open <span aria-hidden>→</span></div>
          </Link>
        ))}
      </div>

      {an.heldBack.length > 0 && <>
      <h3 className="ds-h" data-reveal>Not shown yet</h3>
      <div className="b-card an-held" data-reveal>
        {an.heldBack.map((h) => <div key={h.item}><h4>{h.item}</h4><p>{h.why}</p></div>)}
      </div>
      </>}

      <h3 className="ds-h" data-reveal>Documents behind the charts</h3>
      <div className="b-card an-held" data-reveal>
        <ul className="an-docs">{an.documents.map((d) => <li key={d.label}>{d.url ? <a href={d.url} target="_blank" rel="noopener noreferrer">{d.label}</a> : d.label}<span>{d.pages} pages read</span></li>)}</ul>
      </div>
    </BrandPage>
  );
}
