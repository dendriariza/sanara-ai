import an from "@/lib/gpf/analysis.json";

/** One entry per dataset and company that has an analysis. The Analysis tab lists these; each opens its own overview. */
export type AnalysisEntry = { dataset: string; ticker: string; company: string; industry: string; years: string; lenses: number; charts: number; updated: string; state: "machine" | "reviewed"; href: string; search: string };

export const ANALYSES: AnalysisEntry[] = [
  {
    dataset: "Green Project Financing", ticker: an.company.ticker, company: an.company.name, industry: "Banking",
    years: `${an.years[0]} to ${an.years[1]}`, lenses: an.lenses.length, charts: an.charts.length, updated: an.updated, state: "machine",
    href: "/analysis/green-project-financing/bmri/", search: `${an.company.ticker} ${an.company.name} green project financing banking`.toLowerCase(),
  },
];
