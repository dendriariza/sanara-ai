import gpfFile from "@/lib/gpf/analysis.json";
import ceFile from "@/lib/ce/analysis.json";
import wgjFile from "@/lib/wgj/analysis.json";
import type { Chart } from "@/components/AnalysisCharts";

/** One analysis per dataset and company. Each dataset's file is written by pipeline/gpf_run.py and keyed by ticker. */
export type Analysis = {
  company: { ticker: string; name: string; industry?: string };
  years: [number, number]; updated: string; definitions: string;
  lenses: { key: string; name: string; question: string; charts: string[] }[];
  headline: { label: string; value: string; note: string; lens: string }[];
  charts: Chart[];
  heldBack: { item: string; why: string }[];
  documents: { label: string; url: string | null; pages: number }[];
};
/** subject: how the company is referred to in running text ("the bank's reports"). */
export type AnalysisSet = { slug: string; name: string; subject: string; industry: string; live: boolean; data: Record<string, Analysis> };

/** live: false keeps a dataset's analyses off the public site until a person has looked at them. Set NEXT_PUBLIC_PREVIEW=1 to build them locally. */
const ALL: AnalysisSet[] = [
  { slug: "green-project-financing", name: "Green Project Financing", subject: "bank", industry: "Banking", live: true, data: gpfFile as unknown as Record<string, Analysis> },
  { slug: "workers-green-jobs", name: "Workers and Green Jobs", subject: "company", industry: "Coal mining", live: true, data: wgjFile as unknown as Record<string, Analysis> },
  { slug: "climate-emissions", name: "Climate and Emissions", subject: "company", industry: "Coal mining", live: false, data: ceFile as unknown as Record<string, Analysis> },
];
export const SETS: AnalysisSet[] = ALL.filter((s) => s.live || process.env.NEXT_PUBLIC_PREVIEW === "1");
export const setFor = (slug: string): AnalysisSet | undefined => SETS.find((s) => s.slug === slug);
/** The address uses the ticker in lower case. */
export const analysisFor = (dataset: string, ticker: string): Analysis | undefined => setFor(dataset)?.data[ticker.toUpperCase()];
export const baseFor = (dataset: string, a: Analysis) => `/analysis/${dataset}/${a.company.ticker.toLowerCase()}`;
/** Lenses that have at least one chart for this company. */
export const lensesOf = (a: Analysis) => a.lenses.filter((l) => l.charts.length > 0);
