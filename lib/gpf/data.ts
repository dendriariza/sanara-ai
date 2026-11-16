import analysisFile from "@/lib/gpf/analysis.json";
import type { Chart } from "@/components/AnalysisCharts";

/** Green Project Financing: one analysis per company, written by pipeline/gpf_run.py and keyed by ticker. */
export type Analysis = {
  company: { ticker: string; name: string; industry?: string };
  years: [number, number]; updated: string; definitions: string;
  lenses: { key: string; name: string; question: string; charts: string[] }[];
  headline: { label: string; value: string; note: string; lens: string }[];
  charts: Chart[];
  heldBack: { item: string; why: string }[];
  documents: { label: string; url: string | null; pages: number }[];
};
export const ANALYSIS = analysisFile as unknown as Record<string, Analysis>;
export const TICKERS = Object.keys(ANALYSIS);
/** The address uses the ticker in lower case. */
export const analysisFor = (slug: string): Analysis | undefined => ANALYSIS[slug.toUpperCase()];
export const baseFor = (a: Analysis) => `/analysis/green-project-financing/${a.company.ticker.toLowerCase()}`;
/** Lenses that have at least one chart for this company. */
export const lensesOf = (a: Analysis) => a.lenses.filter((l) => l.charts.length > 0);
