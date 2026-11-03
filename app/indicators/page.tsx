import { getData } from "@/lib/data";
import { Page } from "@/components/Chrome";

export const revalidate = 300; // ISR: pages refresh from the database every 5 minutes

export default async function Indicators() {
  const db = getData();
  const [inds, stats] = await Promise.all([db.listIndicators(), db.stats()]);
  const tags = (xs?: string[] | null, p = "") => (xs ?? []).map((x) => <span key={x} className="tag">{p}{x}</span>);
  return (
    <Page active="Indicators" sampleMode={stats.sample_mode}>
      <div className="pagehead">
        <div>
          <div className="kicker">Taxonomy v0.1</div>
          <h1>Indicator taxonomy and framework cross-walk</h1>
          <p className="lede">
            One SANARA indicator per disclosure concept, mapped to GRI 2021, OJK POJK 51/2017 annex sections, PSPK 1/2
            (ISSB-aligned), TCFD pillars and IFRS S1/S2. SASB codes are sector-specific and resolved per issuer.
          </p>
        </div>
        <div className="meta">{inds.length} indicators<br />Pillars E · S · G · X (cross-cutting)</div>
      </div>
      <div className="section">
        <table className="data">
          <thead>
            <tr><th>ID</th><th>Indicator</th><th>Unit</th><th>Type</th><th>GRI</th><th>OJK</th><th>TCFD / ISSB</th><th>Definition</th></tr>
          </thead>
          <tbody>
            {inds.map((i) => (
              <tr key={i.indicator_id}>
                <td className="tk"><span className="tag">{i.pillar}</span>{i.indicator_id}</td>
                <td>{i.label}</td>
                <td className="dim mono" style={{ fontSize: 12 }}>{i.unit_default ?? "—"}</td>
                <td className="dim">{i.value_type}</td>
                <td>{tags(i.gri)}</td>
                <td>{tags(i.ojk_pojk51, "POJK51 ")}{tags(i.ojk_pspk)}</td>
                <td>{tags(i.tcfd)}{tags(i.issb)}</td>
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
