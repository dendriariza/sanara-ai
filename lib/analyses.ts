import { ANALYSIS, baseFor, lensesOf } from "@/lib/gpf/data";

/** One entry per dataset and company that has an analysis. The Analysis tab lists these; each opens its own overview. */
export type AnalysisEntry = { dataset: string; ticker: string; company: string; industry: string; years: string; lenses: number; charts: number; updated: string; state: "machine" | "reviewed"; href: string; search: string };

export const ANALYSES: AnalysisEntry[] = Object.values(ANALYSIS).map((an) => ({
  dataset: "Green Project Financing", ticker: an.company.ticker, company: an.company.name, industry: an.company.industry || "Banking",
  years: an.years[0] === an.years[1] ? `${an.years[1]}` : `${an.years[0]} to ${an.years[1]}`, lenses: lensesOf(an).length, charts: an.charts.length, updated: an.updated, state: "machine" as const,
  href: `${baseFor(an)}/`, search: `${an.company.ticker} ${an.company.name} green project financing ${an.company.industry ?? ""}`.toLowerCase(),
}));
