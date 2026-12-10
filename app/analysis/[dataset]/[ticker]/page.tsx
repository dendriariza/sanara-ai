import { redirect } from "next/navigation";
import { SETS } from "@/lib/analysisData";

type P = { params: Promise<{ dataset: string; ticker: string }> };
/** Before analyses were listed by company, the lens pages lived one level up; those addresses are still answered here. */
const OLD_LENSES = ["lending", "funding", "sustainability", "disclosure"];
export function generateStaticParams() {
  return [...SETS.flatMap((s) => Object.keys(s.data).map((t) => ({ dataset: s.slug, ticker: t.toLowerCase() }))), ...OLD_LENSES.map((ticker) => ({ dataset: "green-project-financing", ticker }))];
}

/** One company's analysis is now a tab on its company page. */
export default async function AnalysisOverview({ params }: P) {
  const { dataset, ticker } = await params;
  if (dataset === "green-project-financing" && OLD_LENSES.includes(ticker)) redirect(`/companies/bmri/green-project-financing/`);
  redirect(`/companies/${ticker}/${dataset}/`);
}
