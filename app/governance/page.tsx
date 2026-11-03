import { getData } from "@/lib/data";
import { Page } from "@/components/Chrome";

export const revalidate = 300; // ISR: pages refresh from the database every 5 minutes

const IOSCO = [
  ["Transparency of methodology", "Methodology page is public and versioned; every tier links to the methodology version that produced it.", "In place"],
  ["Data quality and sourcing", "Mandatory provenance on every observation (document, page, verbatim quote, extraction method, model id, run id).", "In place"],
  ["Conflicts of interest", "Investor-side, subscriber-pays. No fees from assessed issuers. Staff and advisors disclose issuer holdings.", "Policy drafted"],
  ["Issuer engagement", "Issuers may request a factual-accuracy review of observations; corrections are recorded as superseding rows with reason.", "Policy drafted"],
  ["Internal controls", "Analyst / reviewer separation on assessments; nothing publishes without a second reviewer; audit log on published outputs.", "Schema in place; process pending"],
  ["Model risk (SR 11-7 analogue)", "Extraction model validated against a gold set; disagreement monitoring; change log.", "Gold set in build"],
];

export default async function Governance() {
  const stats = await getData().stats();
  return (
    <Page active="Governance" sampleMode={stats.sample_mode}>
      <div className="pagehead">
        <div>
          <div className="kicker">Governance</div>
          <h1>Independence, controls and data access</h1>
          <p className="lede">
            SANARA Intelligence is a project of SANARA Indonesia, a New York-based network of Indonesian sustainability
            professionals. The platform is built investor-side: it is paid for by users of the analysis, never by the
            issuers assessed.
          </p>
        </div>
        <div className="meta">Status as of 3 Nov 2026</div>
      </div>

      <div className="section">
        <h2>IOSCO 2021 recommendations — mapping</h2>
        <div className="note">Reference: IOSCO, Environmental, Social and Governance (ESG) Ratings and Data Products Providers, Final Report, Nov 2021.</div>
        <table className="data">
          <thead><tr><th>Area</th><th>How SANARA addresses it</th><th>Status</th></tr></thead>
          <tbody>
            {IOSCO.map(([a, b, c]) => (
              <tr key={a}><td style={{ whiteSpace: "nowrap" }}>{a}</td><td style={{ fontSize: 14 }}>{b}</td><td className="dim" style={{ fontFamily: "var(--sans)", fontSize: 12 }}>{c}</td></tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="section prose">
        <h2>Roles and data access</h2>
        <table className="data" style={{ marginTop: 8 }}>
          <thead><tr><th>Role</th><th>Can see</th><th>Can write</th></tr></thead>
          <tbody>
            <tr><td>Public / viewer</td><td style={{ fontSize: 14 }}>Reference data, current non-sample observations, published assessments</td><td style={{ fontSize: 14 }}>—</td></tr>
            <tr><td>Contributor (data partner)</td><td style={{ fontSize: 14 }}>As viewer, plus own contributed rows</td><td style={{ fontSize: 14 }}>Insert observations via API key, tagged with contributor id; no update or delete</td></tr>
            <tr><td>Analyst</td><td style={{ fontSize: 14 }}>Everything including drafts, superseded rows, samples</td><td style={{ fontSize: 14 }}>Observations, commitments, draft assessments</td></tr>
            <tr><td>Reviewer / admin</td><td style={{ fontSize: 14 }}>Everything</td><td style={{ fontSize: 14 }}>Publish or withdraw assessments; methodology versions; audit log is append-only</td></tr>
          </tbody>
        </table>
        <h2>Partner data</h2>
        <p style={{ fontSize: 15 }}>
          Partner-contributed observations enter the same table as SANARA's own extraction, under the same provenance
          rules, and are labelled by source organisation on every row. Partners never receive database credentials;
          access is by scoped API key and is revocable. Contributed rows are never silently merged with SANARA rows —
          where both exist for the same issuer, indicator and period, both are shown with their source.
        </p>
        <h2>Advisory</h2>
        <p style={{ fontSize: 15 }}>
          An advisory secretariat reviews methodology changes before each version takes effect. Members are listed with
          role and industry, and disclose any issuer-related interests.
        </p>
      </div>
    </Page>
  );
}
