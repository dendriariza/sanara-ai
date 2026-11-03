import Link from "next/link";
import { getData } from "@/lib/data";
import { Page, Status, TierBadge } from "@/components/Chrome";

export const revalidate = 300; // ISR: pages refresh from the database every 5 minutes

export default async function Home() {
  const db = getData();
  const [issuers, stats, docs] = await Promise.all([db.listIssuers(), db.stats(), db.listDocuments()]);
  const docsBy = new Map<string, number>();
  for (const d of docs) docsBy.set(d.ticker, (docsBy.get(d.ticker) ?? 0) + 1);

  const order = { covered: 0, in_progress: 1, not_covered: 2 } as const;
  const rows = [...issuers].sort(
    (a, b) => order[a.coverage_status] - order[b.coverage_status] || a.ticker.localeCompare(b.ticker),
  );
  const sectors = Array.from(new Set(issuers.map((i) => i.sector_idx))).sort();

  return (
    <Page active="Coverage" sampleMode={stats.sample_mode}>
      <div className="pagehead">
        <div>
          <div className="kicker">Coverage universe</div>
          <h1>Indonesian listed issuers — sustainability disclosure scrutiny</h1>
          <p className="lede">
            Point-in-time indicators extracted from annual and sustainability reports, each traceable to a
            document, page and verbatim quote. Assessments rate disclosure quality, not corporate virtue.
          </p>
        </div>
        <div className="meta">
          As of 3 Nov 2026<br />Methodology v0.1 · effective 1 Sep 2026<br />Fiscal years in scope: FY2023–FY2024
        </div>
      </div>

      <div className="stats">
        <div className="stat"><div className="n">{stats.universe}</div><div className="l">Issuers in universe</div></div>
        <div className="stat"><div className="n">{stats.issuers_covered}</div><div className="l">Covered</div></div>
        <div className="stat"><div className="n">{stats.issuers_in_progress}</div><div className="l">In progress</div></div>
        <div className="stat"><div className="n">{stats.documents}</div><div className="l">Documents catalogued</div></div>
        <div className="stat"><div className="n">{stats.observations.toLocaleString()}</div><div className="l">Observations</div></div>
        <div className="stat"><div className="n">{stats.observations_verified.toLocaleString()}</div><div className="l">Quote-verified</div></div>
      </div>

      <div className="section">
        <h2>Issuer coverage table</h2>
        <div className="note">
          Sorted by coverage status, then ticker. Tier is the overall disclosure-quality tier under the current
          methodology; NR = not rated (evidence below threshold). Sectors follow IDX-IC: {sectors.join(" · ")}.
        </div>
        <table className="data">
          <thead>
            <tr>
              <th>Ticker</th><th>Issuer</th><th>Sector (IDX-IC)</th><th>SOE</th><th>Status</th>
              <th className="num">Docs</th><th>Tier FY2024</th><th>Since</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((i) => (
              <tr key={i.ticker}>
                <td className="tk">
                  {i.coverage_status === "not_covered" ? i.ticker : <Link href={`/issuers/${i.ticker}/`}>{i.ticker}</Link>}
                </td>
                <td className={i.coverage_status === "not_covered" ? "dim" : ""}>{i.name}</td>
                <td className="dim">{i.sector_idx}</td>
                <td className="dim">{i.is_soe ? "BUMN" : ""}</td>
                <td><Status s={i.coverage_status} /></td>
                <td className="num">{docsBy.get(i.ticker) ?? ""}</td>
                <td>{i.coverage_status === "not_covered" ? "" : <TierBadge t="NR" />}</td>
                <td className="dim mono" style={{ fontSize: 12 }}>{i.coverage_since ?? ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="section">
        <h3>Scope note</h3>
        <p style={{ maxWidth: "72ch", fontSize: 14, color: "var(--ink-2)" }}>
          Initial universe is the LQ45 constituent list; expansion to IDX80 and sector-complete coverage of Energy
          and Basic Materials is the next milestone. Constituent lists are refreshed from IDX at each review.
          "In progress" means documents are catalogued and extraction has started but the evidence threshold for a
          published assessment has not been met.
        </p>
      </div>
    </Page>
  );
}
