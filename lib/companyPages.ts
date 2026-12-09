import { TX } from "@/lib/transition";
import checksFile from "@/lib/checks.json";
import regionalFile from "@/lib/wgj/regional.json";
import { SETS, type Analysis, type AnalysisSet } from "@/lib/analysisData";
import type { Chart } from "@/components/AnalysisCharts";

/** The company page: one page per company, one tab per topic it is covered in, plus Checks and Documents and data.
 *  Each topic tab answers three questions in order; every chart and check carries one evidence label. */

export type Check = {
  topic: string; check: string; item: string; year?: number | null; unit?: string; label: "checked" | "differs" | "outside_estimate" | "pending";
  report?: number | string | null; reportRef?: string | null; outside?: number | string | null; outsideBasis?: string; gap?: number; reason?: string | null;
  source?: { label: string; url: string };
};
export const CHECKS = checksFile as unknown as Record<string, Check[]>;
export const REGIONAL = regionalFile as unknown as {
  districts: { code: number; name: string; province: string; employed: number | null; gemWorkforce: number; share: number | null; workforceLicenceEnding: number; shareLicenceEnding: number | null; unemploymentRate?: number; unemploymentYear?: string; mines: { name: string; companies: string[] }[] }[];
  companies: Record<string, unknown>;
  source: { bps: { employedYear: string } };
  horizon: number;
};

export const LABEL: Record<string, string> = { reported: "Reported", checked: "Checked", differs: "Differs", outside_estimate: "Outside estimate", context: "Context", pending: "Not yet compared" };

/** Which of the three questions a chart answers. Charts not listed answer "what the report says". */
const SECTION: Record<string, "outside" | "local"> = { gem_workforce: "outside", district_exposure: "local" };
const BADGE: Record<string, string> = { gem_workforce: "Outside estimate", district_exposure: "Context" };
export const sectionOf = (c: Chart) => SECTION[c.id] ?? "report";
/** The evidence label shown on a chart: outside data gets its own label, the company's own figures read Reported. */
export const withLabel = (c: Chart): Chart => ({ ...c, badge: BADGE[c.id] ?? (c.badge === "Calculated" ? "Reported · calculated" : c.badge ?? "Reported") });
/** Charts no longer belong to a lens: show each with the first lens text it has (its reading and marks). */
export const lensFor = (c: Chart) => Object.keys(c.lenses)[0] ?? "";

export type Topic = { set: AnalysisSet; an: Analysis };
export const topicsOf = (ticker: string): Topic[] =>
  SETS.flatMap((set) => { const an = set.data[ticker.toUpperCase()]; return an ? [{ set, an }] : []; });
export const allTickers = () => [...new Set([...SETS.flatMap((s) => Object.keys(s.data)), ...Object.keys(TX.companies)])];
export const nameOf = (ticker: string) => topicsOf(ticker)[0]?.an.company.name ?? TX.companies[ticker.toUpperCase()]?.name ?? ticker.toUpperCase();
/** Companies read only for the transition ladder (PLN): no topic pages, a fixed industry line. */
export const industryOf = (ticker: string) => topicsOf(ticker)[0]?.an.company.industry ?? (TX.companies[ticker.toUpperCase()]?.kind === "utility" ? "Electric utility · state-owned, not listed" : "");
export const checksFor = (ticker: string, topic?: string) => (CHECKS[ticker.toUpperCase()] ?? []).filter((c) => !topic || c.topic === topic);
