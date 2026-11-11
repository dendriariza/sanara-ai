import Link from "next/link";
import { notFound } from "next/navigation";
import { getData } from "@/lib/data";
import { TopBar } from "@/components/Chrome";
import { cellStatus, fmtValue, groupOf, isActive, STATUS_LABEL } from "@/lib/disclosure";

export const revalidate = 300; // refresh from the database every 5 minutes
export const dynamicParams = true;

export async function generateStaticParams() {
  const issuers = await getData().listIssuers();
  return issuers.filter((i) => i.coverage_status !== "not_covered").map((i) => ({ ticker: i.ticker }));
}

const day = (s?: string | null) => (s ? new Date(s).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }) : null);

export default async function BankPage({ params }: { params: Promise<{ ticker: string }> }) {
  const { ticker } = await params;
  const db = getData();
  const issuer = await db.getIssuer(ticker.toUpperCase());
  if (!issuer) notFound();
  const [docs, indsAll, obsAll] = await Promise.all([db.listDocuments(issuer.ticker), db.listIndicators(), db.listObservations(issuer.ticker)]);
  const inds = indsAll.filter(isActive);
  const fy = obsAll.length ? Math.max(...obsAll.map((o) => o.period_fy)) : null;
  const obs = obsAll.filter((o) => o.period_fy === fy);
  const byId = new Map(obs.map((o) => [o.indicator_id, o]));
  const docBy = new Map(docs.map((d) => [d.doc_id, d]));
  const reviewed = obs.length > 0;

  const rows = inds.map((ind) => {
    const o = byId.get(ind.indicator_id);
    return { ind, o, status: cellStatus(o, reviewed ? "reviewed" : "awaiting") };
  });
  const disclosed = rows.filter((r) => r.status === "disclosed" || r.status === "partial").length;
  const gaps = rows.filter((r) => r.status === "gap").length;
  const usedDocs = Array.from(new Set(obs.map((o) => o.doc_id))).map((id) => docBy.get(id)).filter(Boolean) as typeof docs;
  const mainDoc = usedDocs.find((d) => d.doc_type === "sustainability_report") ?? usedDocs[0] ?? docs[0];
  const lastReview = obs.reduce<string | null>((m, o) => (!m || o.as_of > m ? o.as_of : m), null);

  const groups: { name: string; rows: typeof rows }[] = [];
  for (const r of rows) {
    const g = groupOf(r.ind);
    const last = groups[groups.length - 1];
    if (last && last.name === g) last.rows.push(r); else groups.push({ name: g, rows: [r] });
  }
  const docTitle = (id: string) => docBy.get(id)?.title || (docBy.get(id)?.doc_type === "sustainability_report" ? "Sustainability Report" : "Report");

  return (
    <>
      <TopBar active="Banks" />
      <section className="b-dark">
        <div className="in">
          <div className="lead sticky">
            <div className="b-crumb"><Link href="/">Compare</Link> / {issuer.ticker}</div>
            <h2 style={{ marginTop: 8 }}>{issuer.name}</h2>
            {reviewed ? (
              <div className="b-big"><span data-count={disclosed}>{disclosed}</span> <small>of {inds.length} disclosed</small></div>
            ) : (
              <div className="b-big" style={{ fontSize: 32 }}>Awaiting review</div>
            )}
            <div className="b-meta">
              {mainDoc && <>Source: {mainDoc.title || "Sustainability Report"}{fy ? `, FY${fy}` : ""}{mainDoc.page_count ? `, ${mainDoc.page_count} pages` : ""}<br /></>}
              {lastReview && <>Reviewed {day(lastReview)}<br /></>}
              {reviewed && <>{gaps} {gaps === 1 ? "gap" : "gaps"} confirmed against the full report<br /></>}
              {mainDoc?.source_url && <a href={mainDoc.source_url} rel="noopener noreferrer" target="_blank">Open the report</a>}
            </div>
          </div>
          <div className="body b-card" style={{ color: "var(--teal)" }}>
            {!reviewed && <p style={{ fontSize: 17, margin: "8px 0" }}>This bank's report has been read. Values appear here once a reviewer has checked each one against the page.</p>}
            {reviewed && groups.map((g) => (
              <div className="ev-group" key={g.name} data-reveal>
                <h3>{g.name}</h3>
                {g.rows.map(({ ind, o, status }) => {
                  const has = o && (status === "disclosed" || status === "partial");
                  const realQuote = o?.quote && !o.quote.startsWith("[");
                  return (
                    <details className="ev" key={ind.indicator_id}>
                      <summary>
                        <span className="id">{ind.indicator_id}</span>
                        <span className="nm">{ind.label}</span>
                        <span className={`vl${has ? "" : " dim"}`}>{has ? fmtValue(o!) : STATUS_LABEL[status]}</span>
                        <span className="pg">{has && o!.page ? `p. ${o!.page}` : ""}</span>
                      </summary>
                      <div className="drawer">
                        {has && realQuote && <div className="q">“{o!.quote}”</div>}
                        <div className="s">
                          {has && <>{docTitle(o!.doc_id)}{o!.page ? `, page ${o!.page}` : ""} · {o!.quote_verified ? "quote checked on the page" : "quote not yet checked"}{status === "partial" ? " · partly disclosed" : ""}{o!.scope_note ? <><br />{o!.scope_note}</> : null}</>}
                          {status === "gap" && <>The full report was searched for this datapoint and nothing was found. A reviewer confirmed the gap{o?.as_of ? ` on ${day(o.as_of)}` : ""}.</>}
                          {status === "na" && <>Marked not applicable to this bank by a reviewer.</>}
                          {status === "unreviewed" && <>Not yet reviewed.</>}
                          {ind.definition && <><br /><span style={{ color: "var(--ink-3)" }}>Definition: {ind.definition}</span></>}
                        </div>
                      </div>
                    </details>
                  );
                })}
              </div>
            ))}
          </div>
        </div>
      </section>
      <div className="b-foot">
        <div>A count of what is disclosed, not a score. This bank was not consulted before publication.</div>
        <div><Link href="/">Compare</Link> · <Link href="/methodology/">Method</Link> · <Link href="/ask/">Sanara.AI</Link></div>
      </div>
    </>
  );
}
