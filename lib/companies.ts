import { getData } from "@/lib/data";
import { appliesTo, cellStatus, fmtValue, groupOf, hasValue, industryOf, isActive, isCovered, isReviewed, type BankState } from "@/lib/disclosure";
import type { Observation } from "@/lib/types";
import type { MxBank, MxInd } from "@/components/Matrix";

export type CompanyRow = MxBank & { disclosed: number; total: number; fy: number | null; industry: string; search: string };

const short = (s: string, n = 60) => (s.length > n ? s.slice(0, n - 1).trimEnd() + "…" : s);

/** Every company in the covered universe with its datapoint statuses, shared by Home and Companies. */
export async function loadCompanies() {
  const db = getData();
  const [issuers, indsAll, docs] = await Promise.all([db.listIssuers(), db.listIndicators(), db.listDocuments()]);
  const inds = indsAll.filter(isActive);
  let list = issuers.filter((i) => isCovered(i.universe_tag));
  if (!list.length) list = issuers.filter((i) => i.coverage_status !== "not_covered");
  const obsBy = new Map<string, Observation[]>();
  await Promise.all(list.map(async (b) => { obsBy.set(b.ticker, await db.listObservations(b.ticker)); }));

  const mxInds: MxInd[] = inds.map((i) => ({ id: i.indicator_id, label: i.label, group: groupOf(i) }));
  const rows: CompanyRow[] = list.map((b) => {
    const obs = obsBy.get(b.ticker) ?? [];
    const industry = industryOf(b);
    // A report counts only once it has really been ingested (it has pages), not when a placeholder row exists.
    const hasReport = docs.some((d) => d.ticker === b.ticker && (d.page_count ?? 0) > 0 && (d.doc_type === "sustainability_report" || d.doc_type === "annual_report"));
    const state: BankState = obs.some(isReviewed) ? "reviewed" : obs.length ? "machine" : hasReport ? "awaiting" : "uncovered";
    const fy = obs.length ? Math.max(...obs.map((o) => o.period_fy)) : null;
    const byId = new Map(obs.filter((o) => o.period_fy === fy).map((o) => [o.indicator_id, o]));
    let total = 0;
    const cells = inds.map((i) => {
      if (!appliesTo(i, industry)) return { status: state === "uncovered" ? "uncovered" : "na", value: "", note: "Not applicable to this industry" };
      total++;
      const o = byId.get(i.indicator_id);
      const status = cellStatus(o, state);
      const shown = o && hasValue(status);
      return {
        status,
        value: shown ? short(fmtValue(o!)) : "",
        note: shown ? `Report page ${o!.page || "—"} · ${status === "machine" ? "not reviewed" : "reviewed"}` : status === "gap" ? "Gap confirmed by reviewer" : "",
      };
    });
    const disclosed = cells.filter((c) => hasValue(c.status as any)).length;
    return {
      ticker: b.ticker, name: b.name, state, cells, disclosed, total, fy, industry,
      search: [b.ticker, b.name, ...(((b as any).aliases as string[] | null) ?? [])].join(" ").toLowerCase(),
      countLabel: state === "reviewed" ? `${disclosed} of ${total}` : state === "machine" ? `${disclosed} · not reviewed` : state === "awaiting" ? "in progress" : "not covered",
    };
  });
  const rank = { reviewed: 0, machine: 1, awaiting: 2, uncovered: 3 } as Record<string, number>;
  rows.sort((a, b) => rank[a.state] - rank[b.state] || b.disclosed - a.disclosed || a.ticker.localeCompare(b.ticker));
  return { inds, mxInds, rows };
}
