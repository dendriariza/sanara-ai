import { Link } from "next-view-transitions";
import { GroupIndex, RowSearch } from "@/components/RowTools";
import { notFound } from "next/navigation";
import { getData } from "@/lib/data";
import CountUp from "@/components/CountUp";
import { TopBar } from "@/components/Chrome";
import { cellStatus, fmtValue, groupOf, hasValue, isActive, isReviewed, STATUS_LABEL } from "@/lib/disclosure";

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
  const [docs, indsAll, obsAll, fin] = await Promise.all([db.listDocuments(issuer.ticker), db.listIndicators(), db.listObservations(issuer.ticker), db.listFinancials(issuer.ticker)]);
  // Financials (Yahoo Finance, attributed): four latest fiscal years, plus latest market cap.
  const FIN_ROWS: [string, string][] = [["revenue", "Revenue"], ["net_income", "Net profit"], ["total_assets", "Total assets"], ["equity", "Equity"]];
  const finYears = [...new Set(fin.filter((f) => f.item !== "market_cap" && f.item !== "employees").map((f) => f.fiscal_year))].sort((a, b) => b - a).slice(0, 4);
  const finCur = fin.find((f) => f.currency && f.item !== "market_cap")?.currency ?? "";
  const mcap = fin.find((f) => f.item === "market_cap");
  const finAt = fin.reduce((m, f) => (f.retrieved_at > m ? f.retrieved_at : m), "");
  const money = (v: number | null | undefined, cur: string) => {
    if (v == null) return "—";
    const a = Math.abs(v), sign = v < 0 ? "−" : "";
    const [d, u] = a >= 1e12 ? [1e12, " tn"] : a >= 1e9 ? [1e9, " bn"] : a >= 1e6 ? [1e6, " mn"] : [1, ""];
    const pre = cur === "IDR" ? "Rp " : cur === "USD" ? "US$ " : cur ? cur + " " : "";
    return sign + pre + (a / d).toLocaleString("en-US", { maximumFractionDigits: a / d >= 100 ? 0 : 1 }) + u;
  };
  const finVal = (item: string, y: number) => fin.find((f) => f.item === item && f.fiscal_year === y)?.value ?? null;
  const inds = indsAll.filter(isActive);
  const fy = obsAll.length ? Math.max(...obsAll.map((o) => o.period_fy)) : null;
  const obs = obsAll.filter((o) => o.period_fy === fy);
  const byId = new Map(obs.map((o) => [o.indicator_id, o]));
  const docBy = new Map(docs.map((d) => [d.doc_id, d]));
  const reviewed = obs.length > 0;                 // the bank has published rows (reviewed or not)
  const anyReviewed = obs.some(isReviewed);
  const nMachine = obs.filter((o) => !isReviewed(o)).length;

  const rows = inds.map((ind) => {
    const o = byId.get(ind.indicator_id);
    return { ind, o, status: cellStatus(o, anyReviewed ? "reviewed" : reviewed ? "machine" : "awaiting") };
  });
  const disclosed = rows.filter((r) => hasValue(r.status)).length;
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
  const slug = (n: string) => "g-" + n.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  const index = groups.map((g) => ({ id: slug(g.name), name: g.name, count: `${g.rows.filter((r) => hasValue(r.status)).length}/${g.rows.length}` }));
  const ingested = docs.some((d) => (d.page_count ?? 0) > 0);
  const docTitle = (id: string) => docBy.get(id)?.title || (docBy.get(id)?.doc_type === "sustainability_report" ? "Sustainability Report" : "Report");

  return (
    <>
      <TopBar active="Banks" />
      <section className="b-dark">
        <div className="in">
          <div className="lead sticky">
            <div className="b-crumb"><Link href="/">Compare</Link> / {issuer.ticker}</div>
            <h2 style={{ marginTop: 8, viewTransitionName: `bank-${issuer.ticker}` }}>{issuer.name}</h2>
            {reviewed ? (
              <div className="b-big"><CountUp to={disclosed} /> <small>of {inds.length} {anyReviewed ? "disclosed" : "found"}</small></div>
            ) : (
              <div className="b-big" style={{ fontSize: 32 }}>{ingested ? "In review" : "Not yet covered"}</div>
            )}
            <div className="b-meta">
              {mainDoc && <>Source: {mainDoc.title || "Sustainability Report"}{fy ? `, FY${fy}` : ""}{mainDoc.page_count ? `, ${mainDoc.page_count} pages` : ""}<br /></>}
              {lastReview && <>{anyReviewed ? "Reviewed" : "Extracted"} {day(lastReview)}<br /></>}
              {anyReviewed && <>{gaps} confirmed {gaps === 1 ? "gap" : "gaps"}<br /></>}
              {nMachine > 0 && <>{nMachine} {nMachine === 1 ? "datapoint" : "datapoints"} not yet reviewed<br /></>}
              {mainDoc?.source_url && <a href={mainDoc.source_url} rel="noopener noreferrer" target="_blank">Open the report</a>}
            </div>
            {reviewed && <GroupIndex groups={index} />}
          </div>
          <div className="body b-card" style={{ color: "var(--teal)" }}>
            {reviewed && (
              <div className="b-pin issuer-pin">
                <div className="who"><b>{issuer.ticker}</b><span>{disclosed} of {inds.length} {anyReviewed ? "disclosed" : "found, not reviewed"}</span></div>
                <RowSearch />
              </div>
            )}
            {reviewed && !anyReviewed && (
              <p className="b-note">These figures were read from the report by the extraction pipeline and have not been checked by a reviewer. Each links to its source page.</p>
            )}
            {!reviewed && (
              <div className="b-wait">
                <h3>{ingested ? "Extraction in progress" : "Report not yet collected"}</h3>
                <p>Figures are published once extraction is complete. Unreviewed figures are marked as such.</p>
                <ol className="steps" style={{ gridTemplateColumns: "repeat(3, 1fr)" }}>
                  {["Report collected", "Extracted (shown as not reviewed)", "Reviewed"].map((t, k) => {
                    const at = ingested ? 1 : 0;
                    return <li key={t} className={k < at ? "done" : k === at ? "now" : ""}><i>{k < at ? "✓" : k + 1}</i><span>{t}</span></li>;
                  })}
                </ol>
                <Link href="/#compare" className="b-pill">Compare banks</Link>
              </div>
            )}
            {reviewed && groups.map((g) => (
              <div className="ev-group" key={g.name} id={slug(g.name)} data-reveal>
                <h3>{g.name}</h3>
                {g.rows.map(({ ind, o, status }) => {
                  const has = o && hasValue(status);
                  const realQuote = o?.quote && !o.quote.startsWith("[");
                  return (
                    <details className="ev" key={ind.indicator_id} data-q={`${ind.indicator_id} ${ind.label} ${has ? fmtValue(o!) : STATUS_LABEL[status]}`.toLowerCase()}>
                      <summary>
                        <span className="id">{ind.indicator_id}</span>
                        <span className="nm">{ind.label}</span>
                        <span className={`vl${has ? "" : " dim"}`}><i className={`dot s-${status}`} aria-hidden />{has ? fmtValue(o!) : STATUS_LABEL[status]}</span>
                        <span className="pg">{has && o!.page ? `p. ${o!.page}` : ""}</span>
                      </summary>
                      <div className="drawer">
                        {has && realQuote && <div className="q">“{o!.quote}”</div>}
                        <div className="s">
                          {has && <>{docTitle(o!.doc_id)}{o!.page ? `, page ${o!.page}` : ""} · {status === "machine" ? "not reviewed" : o!.quote_verified ? "quote verified" : "quote not verified"}{status === "partial" ? " · partly disclosed" : ""}{o!.scope_note ? <><br />{o!.scope_note}</> : null}</>}
                          {status === "gap" && <>Not found in the report. Gap confirmed by a reviewer{o?.as_of ? ` on ${day(o.as_of)}` : ""}.</>}
                          {status === "machine_gap" && <>Not found in the report by the extraction pipeline. Not yet reviewed.</>}
                          {status === "na" && <>Not applicable to this bank, per reviewer.</>}
                          {status === "unreviewed" && <>Not reviewed. No figure is published for this datapoint yet.</>}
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
      {finYears.length > 0 && (
        <section className="b-sec" style={{ paddingTop: 0 }}>
          <div className="b-card b-fin" data-reveal>
            <div className="b-fin-head">
              <h3>Financials</h3>
              {mcap && <span>Market cap {money(mcap.value, mcap.currency ?? finCur)}</span>}
            </div>
            <div className="b-fin-scroll">
              <table>
                <thead><tr><th />{finYears.map((y) => <th key={y}>FY{y}</th>)}</tr></thead>
                <tbody>
                  {FIN_ROWS.map(([k, label]) => (
                    <tr key={k}><td>{label}</td>{finYears.map((y) => <td key={y}>{money(finVal(k, y), finCur)}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="b-fin-src">
              Source: <a href={`https://finance.yahoo.com/quote/${fin[0].source_symbol ?? issuer.ticker + ".JK"}/financials/`} target="_blank" rel="noopener noreferrer">Yahoo Finance</a>
              {finAt && <>, retrieved {day(finAt)}</>}. Reported in {finCur || "the company's reporting currency"}. Not reviewed by SANARA.
            </p>
          </div>
        </section>
      )}
      <div className="b-foot">
        <div>Counts of disclosed datapoints, not a rating. Based on the published report; the bank was not consulted.</div>
        <div><Link href="/">Compare</Link> · <Link href="/methodology/">Method</Link> · <Link href="/ask/">Sanara.AI</Link></div>
      </div>
    </>
  );
}
