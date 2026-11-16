import { Link } from "next-view-transitions";
import { BrandPage } from "@/components/Chrome";
import type { Dataset } from "@/lib/datasets";
import gpf from "@/lib/gpf/public.json";

const STATE_LABEL: Record<string, string> = { done: "Done", active: "In progress", todo: "Not started" };
const cls = (s: string) => (s.startsWith("Located, page") ? "ok" : s.startsWith("Located") ? "pend" : "none");

/** Public page for a dataset under pilot: where the work stands, the definitions, and the documents.
 *  Company figures and findings are not shown here; they stay on the staff page until reviewed. */
export function GpfProgress({ d }: { d: Dataset }) {
  const by = gpf.counts.byStatus as Record<string, number>;
  return (
    <BrandPage active="Datasets" wide kicker={<><Link href="/datasets/">Datasets</Link> / Pilot under way</>}
      title={d.name} lede={d.summary}
      meta={<>Pilot company<br /><b>{gpf.pilot.name}</b><br />Years {gpf.window}<br />Updated {gpf.updated}</>}>

      <div className="b-card gp-card" data-reveal>
        <h3>Where the work stands</h3>
        <ol className="gp-stages">
          {gpf.stages.map((s, i) => (
            <li key={s.name} className={s.state}>
              <div className="n">{s.state === "done" ? "✓" : i + 1}</div>
              <div className="t">{s.name}<em>{STATE_LABEL[s.state]}</em></div>
              <p>{s.note}</p>
            </li>
          ))}
        </ol>
        <dl className="gp-nums">
          <div><dt>Datapoints defined</dt><dd>{gpf.counts.total}</dd></div>
          <div><dt>Located in a report, page-checked</dt><dd>{by["Located, page-checked"] ?? 0}</dd></div>
          <div><dt>Located, check pending</dt><dd>{by["Located, check pending"] ?? 0}</dd></div>
          <div><dt>Not located yet</dt><dd>{by["Not located yet"] ?? 0}</dd></div>
          <div><dt>Documents read</dt><dd>{gpf.counts.docsRead}<small> of {gpf.counts.docsTotal}</small></dd></div>
        </dl>
        <p className="gp-note">“Located” means the pilot company’s reports print a figure or statement for the datapoint. Figures read so far are charted in Analysis and marked not reviewed until a reviewer has checked each against its source page.</p>
      </div>

      <h3 className="ds-h" data-reveal>Datapoints</h3>
      <div className="b-card gp-card gp-list" data-reveal>
        {gpf.blocks.map((b) => {
          const ok = b.datapoints.filter((x) => cls(x.status) !== "none").length;
          return (
            <details className="gp-block" key={b.letter}>
              <summary>
                <span className="l">{b.letter}</span>
                <span className="nm">{b.name}</span>
                <span className="ct">{b.datapoints.length} datapoints</span>
                <span className="pg">{ok} of {b.datapoints.length} located</span>
              </summary>
              <div className="gp-dps">
                {b.datapoints.map((x) => (
                  <div className="gp-dp" key={x.id}>
                    <div className="id">{x.id}</div>
                    <div>
                      <h4>{x.name}<span className={`gp-chip ${cls(x.status)}`}>{x.status}</span></h4>
                      <p>{x.definition}</p>
                      <p className="how"><b>How it is recorded.</b> {x.rule}</p>
                      <p className="mt">{[x.unit && x.unit !== "—" ? `Unit: ${x.unit}` : `Answer: ${x.type}`, x.scope, x.reference].filter(Boolean).join(" · ")}</p>
                    </div>
                  </div>
                ))}
              </div>
            </details>
          );
        })}
      </div>

      <h3 className="ds-h" data-reveal>Bonds and other labelled funding</h3>
      <div className="b-card gp-card gp-list" data-reveal>
        <p className="gp-lead">A bond is not a yearly figure, so each instrument has its own record. What the proceeds were used for is kept as a dated snapshot from every report, because banks change the allocation over time.</p>
        <details className="gp-block">
          <summary><span className="l">I</span><span className="nm">Instrument record</span><span className="ct">{gpf.instrumentFields.length} fields</span><span className="pg" /></summary>
          <div className="gp-dps">
            {gpf.instrumentFields.map((f) => (
              <div className="gp-dp slim" key={f.field}><div className="id" /><div><h4>{f.field}</h4>{f.how && <p>{f.how}</p>}</div></div>
            ))}
          </div>
        </details>
      </div>

      <h3 className="ds-h" data-reveal>External checks</h3>
      <div className="b-card gp-card gp-list" data-reveal>
        <p className="gp-lead">Questions asked of sources outside the company’s own reports. These results are kept apart from disclosure data and never overwrite a disclosed figure.</p>
        <details className="gp-block">
          <summary><span className="l">X</span><span className="nm">Checklist</span><span className="ct">{gpf.externalChecks.length} questions</span><span className="pg" /></summary>
          <div className="gp-dps">
            {gpf.externalChecks.map((c) => (
              <div className="gp-dp" key={c.id}>
                <div className="id">{c.id}</div>
                <div><h4>{c.question}</h4><p className="how"><b>Where we look.</b> {c.where}</p><p className="how"><b>What is recorded.</b> {c.record}</p></div>
              </div>
            ))}
          </div>
        </details>
        <details className="gp-block">
          <summary><span className="l">R</span><span className="nm">Rules for external checks</span><span className="ct">{gpf.externalRules.length} rules</span><span className="pg" /></summary>
          <div className="gp-dps">
            {gpf.externalRules.map((r, i) => <div className="gp-dp slim" key={i}><div className="id">{i + 1}</div><div><p>{r}</p></div></div>)}
          </div>
        </details>
      </div>

      <h3 className="ds-h" data-reveal>Documents for the pilot</h3>
      <div className="b-card gp-card" data-reveal>
        <div className="gp-docs">
          {gpf.documents.map((x) => (
            <div className="gp-doc" key={x.title}>
              <div><a href={x.url} target="_blank" rel="noopener noreferrer">{x.title}</a><small>{x.publisher}</small></div>
              <div className="use">{x.use}</div>
              <div><span className={`gp-chip ${x.state === "checked" || x.state === "part" ? "ok" : x.state === "web" ? "pend" : "none"}`}>{x.label}</span></div>
            </div>
          ))}
        </div>
        <p className="gp-note">“Read by the pipeline” means the pages the pipeline located were each read twice and the figures are shown as not reviewed. “Read on the web for scoping only” means the document was consulted when the definitions were written and has not been through the pipeline. Definitions version {gpf.version}.</p>
      </div>

      <div className="gp-foot" data-reveal>
        <p>Unreviewed figures for the pilot company are charted in Analysis, each marked not reviewed. Working notes stay with staff.</p>
        <div><Link href="/analysis/" className="b-pill">Analysis</Link> <Link href="/admin/datasets/green-project-financing/" className="gp-back">Staff view</Link> <Link href="/datasets/" className="gp-back">All datasets</Link></div>
      </div>
    </BrandPage>
  );
}
