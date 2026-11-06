import { getData } from "@/lib/data";
import { Page } from "@/components/Chrome";

export const revalidate = 300; // ISR: pages refresh from the database every 5 minutes

export default async function Indicators() {
  const db = getData();
  const [all, stats] = await Promise.all([db.listIndicators(), db.stats()]);
  const inds = all.filter((i: any) => (i.status ?? "active") === "active");
  const tags = (xs?: string[] | null, p = "") => (xs ?? []).map((x) => <span key={x} className="tag">{p}{x}</span>);
  return (
    <Page active="Indicators" sampleMode={stats.sample_mode}>
      <div className="pagehead">
        <div>
          <div className="kicker">Taxonomy v1.0 · Datapoints Methodology</div>
          <h1>Datapoint taxonomy: green jobs and worker attributes</h1>
          <p className="lede">
            One datapoint per disclosure concept, each with a definition, a scoring rule and the standard it typically sits
            under (POJK 51/2017, SEOJK 16/2021, GRI, national green-jobs policy). General-disclosure datapoints (D) describe the
            report; worker-attribute datapoints (W) are grouped by the attribute a worker would weigh.
          </p>
        </div>
        <div className="meta">{inds.length} datapoints<br />D general disclosure · W worker attribute</div>
      </div>
      <div className="section">
        <table className="data">
          <thead>
            <tr><th>ID</th><th>Datapoint</th><th>Attribute</th><th>Scope</th><th>Unit</th><th>Type</th><th>Reference</th><th>Definition</th></tr>
          </thead>
          <tbody>
            {inds.map((i) => (
              <tr key={i.indicator_id}>
                <td className="tk"><span className="tag">{i.pillar}</span>{i.indicator_id}</td>
                <td>{i.label}</td>
                <td className="dim">{(i as any).theme || "—"}</td>
                <td className="dim">{(i as any).scope || "—"}</td>
                <td className="dim mono" style={{ fontSize: 12 }}>{i.unit_default ?? (i.value_type === "boolean" ? "Y/N" : "—")}</td>
                <td className="dim">{i.value_type}</td>
                <td style={{ fontSize: 13 }}>{(i as any).typical_reference || tags(i.gri)}</td>
                <td style={{ fontSize: 14, color: "var(--ink-2)", maxWidth: 360 }}>{i.definition}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="section prose">
        <h3>Mapping discipline</h3>
        <p style={{ fontSize: 14, color: "var(--ink-2)" }}>
          Mappings are maintained as data (the <code>indicators</code> table), not in code, and versioned with the
          methodology. A mapping is recorded only where the framework's own definition is materially equivalent;
          partial overlaps are noted in the methodology note rather than mapped. PSPK paragraph references track the
          OJK exposure drafts and will be re-cut on final issuance.
        </p>
      </div>
    </Page>
  );
}
