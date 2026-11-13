import { Link } from "next-view-transitions";
import { BrandPage } from "@/components/Chrome";
import an from "@/lib/gpf/analysis.json";

export const metadata = { title: "Analysis — Sanara Intelligence" };
const BASE = "/analysis/green-project-financing";

/** Analysis: one set of charts per dataset, read through four lenses. The first dataset is Green Project Financing, piloted on one bank. */
export default function Analysis() {
  return (
    <BrandPage active="Analysis" wide kicker="Analysis"
      title={<>Four ways to <span className="b-em" style={{ color: "var(--lime)" }}>read</span> the same figures</>}
      lede="The charts are the same for every reader. Each lens marks the figures a lending, funding, sustainability or disclosure reader would point to."
      meta={<>Green Project Financing<br /><b>{an.company.name}</b><br />Years {an.years[0]} to {an.years[1]}<br />Updated {an.updated}</>}>

      <p className="an-banner" data-reveal><b>Not reviewed.</b> These figures were read from the bank’s published reports by a pilot pipeline and have not yet been checked by a reviewer. Every chart links to the pages its figures come from. This is a description of what the reports print, not a rating and not investment advice.</p>

      <div className="an-tiles" data-reveal="stagger">
        {an.headline.map((h) => (
          <Link href={`${BASE}/${h.lens}/`} className="an-tile" key={h.label}>
            <span>{h.label}</span><b>{h.value}</b><small>{h.note}</small>
          </Link>
        ))}
      </div>

      <h3 className="ds-h" data-reveal>Choose a lens</h3>
      <div className="ds-grid an-lenses" data-reveal="stagger">
        {an.lenses.map((l) => (
          <Link className="ds-card" href={`${BASE}/${l.key}/`} key={l.key}>
            <div className="k"><span>Lens</span><em>{l.charts.length} charts</em></div>
            <h3>{l.name}</h3>
            <p>{l.question}</p>
            <div className="more">Open <span aria-hidden>→</span></div>
          </Link>
        ))}
      </div>

      <h3 className="ds-h" data-reveal>Not shown yet</h3>
      <div className="b-card an-held" data-reveal>
        {an.heldBack.map((h) => <div key={h.item}><h4>{h.item}</h4><p>{h.why}</p></div>)}
      </div>

      <h3 className="ds-h" data-reveal>Documents behind the charts</h3>
      <div className="b-card an-held" data-reveal>
        <ul className="an-docs">{an.documents.map((d) => <li key={d.label}>{d.url ? <a href={d.url} target="_blank" rel="noopener noreferrer">{d.label}</a> : d.label}<span>{d.pages} pages read</span></li>)}</ul>
        <p className="an-note">Definitions of every datapoint are on the <Link href="/datasets/green-project-financing/">dataset page</Link>.</p>
      </div>
    </BrandPage>
  );
}
