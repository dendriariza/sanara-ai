import type { Indicator, Observation } from "./types";

export type CellStatus = "disclosed" | "partial" | "gap" | "na" | "machine" | "machine_gap" | "unreviewed" | "awaiting" | "uncovered";
export type BankState = "reviewed" | "machine" | "awaiting" | "uncovered";

export const STATUS_LABEL: Record<CellStatus, string> = {
  disclosed: "Disclosed", partial: "Partly disclosed", gap: "Confirmed gap", na: "Not applicable",
  machine: "Not reviewed", machine_gap: "Not found, not reviewed",
  unreviewed: "Not reviewed", awaiting: "In progress", uncovered: "Not covered",
};

/** Status of one datapoint for one bank. Rows published straight from the pipeline carry
 *  review_state = 'unreviewed' and are shown as "Not reviewed" until a reviewer decides on them. */
export function cellStatus(o: Observation | undefined, bank: BankState): CellStatus {
  if (bank === "uncovered") return "uncovered";
  if (bank === "awaiting") return "awaiting";
  if (!o) return "unreviewed";
  const ds = (o as any).disclosure_status as string | undefined;
  if (!isReviewed(o)) return ds === "not_disclosed" || ds === "not_applicable" ? "machine_gap" : "machine";
  if (ds === "not_disclosed") return "gap";
  if (ds === "not_applicable") return "na";
  if (ds === "partially_disclosed") return "partial";
  return "disclosed";
}

export function fmtValue(o: Observation): string {
  if (o.value_num != null) {
    const n = Number(o.value_num), u = o.unit ?? "";
    if (u === "IDR") {
      if (Math.abs(n) >= 1e12) return `Rp${(n / 1e12).toLocaleString("en-US", { maximumFractionDigits: 1 })} tn`;
      if (Math.abs(n) >= 1e9) return `Rp${(n / 1e9).toLocaleString("en-US", { maximumFractionDigits: 1 })} bn`;
      if (Math.abs(n) >= 1e6) return `Rp${(n / 1e6).toLocaleString("en-US", { maximumFractionDigits: 1 })} mn`;
      return `Rp${n.toLocaleString("en-US")}`;
    }
    const s = n.toLocaleString("en-US", { maximumFractionDigits: 2 });
    if (u === "%") return `${s}%`;
    if (!u || u === "count") return s;
    return `${s} ${u}`;
  }
  if (o.value_bool != null) return o.value_bool ? "Yes" : "No";
  return o.value_text ?? "";
}

export function groupOf(i: Indicator): string {
  const theme = ((i as any).theme as string | null | undefined)?.trim();
  if (theme) return theme;
  return i.pillar === "D" ? "General disclosure" : "Other";
}

export const isReviewed = (o: Observation) => ((o as any).review_state ?? "reviewed") === "reviewed";
export const hasValue = (s: CellStatus) => s === "disclosed" || s === "partial" || s === "machine";
export const isActive = (i: Indicator) => ((i as any).status ?? "active") === "active";
export const isPilot = (tags: string[] | null | undefined) => (tags ?? []).includes("GJ-PILOT");

/** Companies shown on the site: the bank and coal pilots. */
export const isCovered = (tags: string[] | null | undefined) => (tags ?? []).some((t) => t === "GJ-PILOT" || t === "COAL-PILOT");
export function industryOf(i: { universe_tag?: string[] | null; subsector_idx?: string | null; sector_idx?: string | null }): string {
  const tags = i.universe_tag ?? [];
  if (tags.includes("COAL-PILOT")) return "Coal mining";
  if (tags.includes("GJ-PILOT")) return "Banking";
  return i.subsector_idx || i.sector_idx || "Other";
}
/** Datapoints written for one industry (label ends "(banks)") do not count for the others. */
export const appliesTo = (i: Indicator, industry: string) => !/\(banks?\)/i.test(i.label) || industry === "Banking";
