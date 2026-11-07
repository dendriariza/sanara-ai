import Link from "next/link";
import { notFound } from "next/navigation";
import { getData } from "@/lib/data";
import { Page, Status, TierBadge, fmt, DISCLOSURE_LABEL } from "@/components/Chrome";
import type { Layer } from "@/lib/types";

export const revalidate = 300; // ISR: refresh from the database every 5 minutes
export const dynamicParams = true; // tickers added after the build render on first request

export async function generateStaticParams() {
  const issuers = await getData().listIssuers();
  return issuers.filter((i) => i.coverage_status !== "not_covered").map((i) => ({ ticker: i.ticker }));
}

const LAYER_LABEL: Record<Layer, string> = {
  completeness: "Completeness vs mandate",
  consistency: "Internal consistency",
  assurance: "Assurance credibility",
  commitment_gap: "Commitment–action gap",
  specificity: "Specificity",
  taxonomy_alignment: "TKBI taxonomy alignment",
  overall: "Overall",
};
const LAYERS: Layer[] = ["completeness", "consistency", "assurance", "commitment_gap", "specificity", "taxonomy_alignment"];

export default async function IssuerPage({ params }: { params: Promise<{ ticker: string }> }) {
  const { ticker } = await params;
  const db = getData();
  const issuer = await db.getIssuer(ticker);
  if (!issuer) notFound();
  const [docs, inds, obs, asmts, stats] = await Promise.all([
    db.listDocuments(issuer.ticker), db.listIndicators(), db.listObservations(issuer.ticker),
    db.listAssessments(issuer.ticker), db.stats(),
  ]);
  const indBy = new Map(inds.map((i) => [i.indicator_id, i]));
  const docBy = new Map(docs.map((d) => [d.doc_id, d]));
  const overall = asmts.find((a) => a.layer === "overall");
  const byLayer = new Map(asmts.map((a) => [a.layer, a]));
  const fy = Math.max(2024, ...obs.map((o) => o.period_fy));
  const years = Array.from(new Set(obs.map((o) => o.period_fy))).sort((a, b) => b - a);

  const activeInds = inds.filter((i: any) => (i.status ?? "active") === "active" || obs.some((o) => o.indicator_id === i.indicator_id));
  const indicatorRows = activeInds.map((ind) => {
    const cells = years.map((y) => obs.find((o) => o.indicator_id === ind.indicator_id && o.period_fy === y) ?? null);
    return { ind, cells };
  });

  return (
    <Page active="Coverage" sampleMode={stats.sample_mode}>
      <div className="pagehead">
        <div>
          <div className="kicker"><Link href="/">Coverage</Link> / Issuer</div>
          <h1><span className="mono">{issuer.ticker}</span> &nbsp; {issuer.name}</h1>
          <div style={{ marginTop: 8, display: "flex", gap: 16, alignItems: "center", fontFamily: "var(--sans)", fontSize: 13 }}>
            <span>{issuer.sector_idx}{issuer.subsector_idx ? ` · ${issuer.subsector_idx}` : ""}</span>
            {issuer.is_soe && <span className="tag">BUMN</span>}
            {issuer.former_name && <span className="dim" style={{ color: "var(--ink-3)" }}>formerly {issuer.former_name}</span>}
            <Status s={issuer.coverage_status} />
          </div>
        </div>
        <div className="meta">
          Disclosure tier FY{fy} <TierBadge t={overall?.tier} /><br />
          Methodology v{overall?.methodology_version ?? "0.1"} · {overall?.status ?? "draft"}<br />
          Coverage since {issuer.coverage_since ?? "—"}
        </div>
      </div>

      <div className="cols" style={{ marginTop: 24 }}>
        <div className="left">
          <h3>Assessment</h3>
          <dl className="kv">
            {LAYERS.map((l) => {
              const a = byLayer.get(l);
              return (
                <div key={l} style={{ display: "contents" }}>
                  <dt>{LAYER_LABEL[l]}</dt>
                  <dd><TierBadge t={a?.tier} />{a?.score != null && <span className="mono" style={{ marginLeft: 8 }}>{a.score}</span>}</dd>
                </div>
              );
            })}
          </dl>
          <p style={{ marginTop: 14 }}>
            {overall?.rationale ??
              "No assessment has been produced for this issuer under the current methodology."}
          </p>
          <p style={{ fontSize: 14, color: "var(--ink-2)" }}>
            Tiers describe the quality and verifiability of what the issuer discloses — completeness against the
            OJK mandate, internal consistency across documents, credibility of external assurance, the gap between
            stated commitments and reported action, specificity of targets, and alignment claims under the TKBI
            taxonomy. They are not a measure of environmental or social performance.
          </p>

          <h3 style={{ marginTop: 28 }}>Documents</h3>
          <table className="data" style={{ fontSize: 13 }}>
            <thead><tr><th>FY</th><th>Document</th><th>Lang</th><th className="num">Pages</th><th>Assurance</th></tr></thead>
            <tbody>
              {docs.map((d) => (
                <tr key={d.doc_id}>
                  <td className="mono">{d.fiscal_year}</td>
                  <td>{d.title ?? d.doc_type}<div className="src mono">{d.doc_id}</div></td>
                  <td className="dim">{d.language}</td>
                  <td className="num">{d.page_count ?? "—"}</td>
                  <td className="dim">{d.assurance_level ? `${d.assurance_level}${d.assurance_provider ? " · " + d.assurance_provider : ""}` : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="right">
          <h3>Indicators</h3>
          <div className="note" style={{ fontFamily: "var(--sans)", fontSize: 12, color: "var(--ink-3)", margin: "6px 0 10px" }}>
            Values as disclosed; boundary and basis in the scope note. Source line gives document, page and verbatim quote.
          </div>
          <table className="data">
            <thead>
              <tr>
                <th>Indicator</th>
                {years.map((y) => <th key={y} className="num">FY{y}</th>)}
                <th>Frameworks</th>
              </tr>
            </thead>
            <tbody>
              {indicatorRows.map(({ ind, cells }) => (
                <tr key={ind.indicator_id}>
                  <td>
                    <span className="tag">{ind.pillar}</span>{ind.label}
                    <div className="src mono">{ind.indicator_id}</div>
                  </td>
                  {cells.map((o, k) => (
                    <td key={k} className="num">
                      {o ? (
                        <>
                          {o.is_sample && <div><span className="sample">SAMPLE</span></div>}
                          {o.value_num != null ? fmt(o.value_num, o.unit) : o.value_bool != null ? (o.value_bool ? "Yes" : "No")
                            : o.value_text ?? <span className="dim">{DISCLOSURE_LABEL[(o as any).disclosure_status] ?? "—"}</span>}
                          <div className="src" style={{ textAlign: "right", fontFamily: "var(--sans)" }}>
                            {docBy.get(o.doc_id)?.title ?? o.doc_id}{o.page ? `, p.${o.page}` : " — searched, not found"}
                            {o.quote_verified ? " ✓" : ""}
                            {o.quote && !o.is_sample && !o.quote.startsWith("[") && <div className="q">“{o.quote}”</div>}
                          </div>
                        </>
                      ) : <span className="dim">—</span>}
                    </td>
                  ))}
                  <td style={{ fontSize: 12 }}>
                    {(ind.gri ?? []).map((g) => <span key={g} className="tag">GRI {g}</span>)}
                    {(ind.ojk_pojk51 ?? []).map((g) => <span key={g} className="tag">POJK51 {g}</span>)}
                    {(ind.tcfd ?? []).map((g) => <span key={g} className="tag">TCFD {g}</span>)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </Page>
  );
}
