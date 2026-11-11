import Link from "next/link";
import { getData } from "@/lib/data";
import { TopBar } from "@/components/Chrome";
import Matrix, { type MxBank, type MxInd } from "@/components/Matrix";
import { cellStatus, fmtValue, groupOf, isActive, isPilot, type BankState } from "@/lib/disclosure";
import type { Observation } from "@/lib/types";

export const revalidate = 300; // refresh from the database every 5 minutes

const short = (s: string, n = 60) => (s.length > n ? s.slice(0, n - 1).trimEnd() + "…" : s);

export default async function Home() {
  const db = getData();
  const [issuers, indsAll, docs] = await Promise.all([db.listIssuers(), db.listIndicators(), db.listDocuments()]);
  const inds = indsAll.filter(isActive);
  let banks = issuers.filter((i) => isPilot(i.universe_tag));
  if (!banks.length) banks = issuers.filter((i) => i.coverage_status !== "not_covered");
  const obsBy = new Map<string, Observation[]>();
  await Promise.all(banks.map(async (b) => { obsBy.set(b.ticker, await db.listObservations(b.ticker)); }));

  const mxInds: MxInd[] = inds.map((i) => ({ id: i.indicator_id, label: i.label, group: groupOf(i) }));
  const rows: (MxBank & { disclosed: number; fy: number | null })[] = banks.map((b) => {
    const obs = obsBy.get(b.ticker) ?? [];
    const hasReport = docs.some((d) => d.ticker === b.ticker && (d.doc_type === "sustainability_report" || d.doc_type === "annual_report"));
    const state: BankState = obs.length ? "reviewed" : hasReport ? "awaiting" : "uncovered";
    const fy = obs.length ? Math.max(...obs.map((o) => o.period_fy)) : null;
    const byId = new Map(obs.filter((o) => o.period_fy === fy).map((o) => [o.indicator_id, o]));
    const cells = inds.map((i) => {
      const o = byId.get(i.indicator_id);
      const status = cellStatus(o, state);
      const shown = o && (status === "disclosed" || status === "partial");
      return {
        status,
        value: shown ? short(fmtValue(o!)) : "",
        note: shown ? `Report page ${o!.page || "—"} · reviewed` : status === "gap" ? "Full report searched · reviewed" : "",
      };
    });
    const disclosed = cells.filter((c) => c.status === "disclosed" || c.status === "partial").length;
    return {
      ticker: b.ticker, name: b.name, state, cells, disclosed, fy,
      countLabel: state === "reviewed" ? `${disclosed} of ${inds.length}` : state === "awaiting" ? "in review" : "not covered",
    };
  });
  const rank = { reviewed: 0, awaiting: 1, uncovered: 2 } as Record<string, number>;
  rows.sort((a, b) => rank[a.state] - rank[b.state] || b.disclosed - a.disclosed || a.ticker.localeCompare(b.ticker));

  const reviewed = rows.filter((r) => r.state === "reviewed");
  const reports = rows.filter((r) => r.state !== "uncovered").length;
  const fy = reviewed.find((r) => r.fy)?.fy ?? null;
  const firstValue = Math.max(0, reviewed.length ? reviewed[0].cells.findIndex((c) => c.status === "disclosed" && /\d/.test(c.value)) : 0);

  return (
    <>
      <TopBar active="Compare" />
      <section className="b-hero">
        <div className="in">
          <div className="b-eyebrow">Indonesian banks{fy ? ` · FY${fy} sustainability reports` : ""}</div>
          <h1>What Indonesia's banks disclose. And what they <span className="b-em">don't.</span></h1>
          <p>{inds.length} datapoints on workers and green jobs. Each one traced to a page, or confirmed missing.</p>
        </div>
      </section>
      <section className="b-stats">
        <div className="in">
          <div className="b-stat"><div className="n">{inds.length}</div><div className="l">datapoints per bank</div></div>
          <div className="b-stat"><div className="n">{reports}</div><div className="l">reports read, of {rows.length} banks</div></div>
          <div className="b-stat"><div className="n">{reviewed.length}</div><div className="l">{reviewed.length === 1 ? "bank" : "banks"} fully reviewed</div></div>
          <div className="b-stat"><div className="n">0</div><div className="l">figures without a page</div></div>
        </div>
      </section>

      <section className="b-sec" id="compare">
        <h2>Compare the <span className="b-em">banks</span></h2>
        <p className="b-sub">One mark per datapoint. Select any mark.</p>
        {mxInds.length > 0 && rows.length > 0
          ? <Matrix inds={mxInds} banks={rows} initial={firstValue} />
          : <div className="b-card">No banks are loaded yet.</div>}
      </section>

      <section className="b-sec" id="banks" style={{ paddingTop: 0 }}>
        <h2>The <span className="b-em">banks</span></h2>
        <p className="b-sub">Open a reviewed bank to see every datapoint with its page and quote.</p>
        <div className="b-banks">
          {rows.map((r) => r.state === "reviewed" ? (
            <Link className="b-bank" href={`/issuers/${r.ticker}/`} key={r.ticker}>
              <div className="t">{r.ticker}</div><div className="nm">{r.name}</div>
              <div className="c">{r.disclosed} of {inds.length} disclosed</div>
            </Link>
          ) : (
            <div className="b-bank" key={r.ticker} style={{ opacity: 0.75 }}>
              <div className="t">{r.ticker}</div><div className="nm">{r.name}</div>
              <div className="c">{r.state === "awaiting" ? "Report read, awaiting review" : "Not yet covered"}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="b-dark">
        <div className="in" style={{ alignItems: "center" }}>
          <div className="lead">
            <h2>Ask it in <span className="b-em" style={{ color: "var(--lime)" }}>plain words</span></h2>
            <p style={{ fontSize: 18, lineHeight: 1.5, color: "#c9d6d2", margin: "14px 0 26px", maxWidth: "24em" }}>
              Sanara.AI answers only from reviewed rows, and cites each one.
            </p>
            <Link href="/ask/" className="b-pill" style={{ background: "var(--lime)", color: "var(--teal)" }}>Open Sanara.AI</Link>
          </div>
        </div>
      </section>

      <div className="b-foot">
        <div>A count of what is disclosed, not a score. Banks were not consulted before publication.</div>
        <div><Link href="/methodology/">Method</Link> · <Link href="/indicators/">Datapoints</Link> · SANARA Indonesia, New York</div>
      </div>
    </>
  );
}
