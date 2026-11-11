import type { Indicator, Observation } from "./types";

export type CellStatus = "disclosed" | "partial" | "gap" | "na" | "unreviewed" | "awaiting" | "uncovered";
export type BankState = "reviewed" | "awaiting" | "uncovered";

export const STATUS_LABEL: Record<CellStatus, string> = {
  disclosed: "Disclosed", partial: "Partly disclosed", gap: "Confirmed gap", na: "Not applicable",
  unreviewed: "Not yet reviewed", awaiting: "Awaiting review", uncovered: "Not yet covered",
};

/** Status of one datapoint for one bank. Only reviewed observations are public, so a bank with a report
 *  on file but no reviewed rows is "awaiting" as a whole. */
export function cellStatus(o: Observation | undefined, bank: BankState): CellStatus {
  if (bank === "uncovered") return "uncovered";
  if (bank === "awaiting") return "awaiting";
  if (!o) return "unreviewed";
  const ds = (o as any).disclosure_status as string | undefined;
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

export const isActive = (i: Indicator) => ((i as any).status ?? "active") === "active";
export const isPilot = (tags: string[] | null | undefined) => (tags ?? []).includes("GJ-PILOT");
