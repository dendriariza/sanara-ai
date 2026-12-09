import { redirect } from "next/navigation";
import { SETS, lensesOf } from "@/lib/analysisData";

type P = { params: Promise<{ dataset: string; ticker: string; lens: string }> };
export function generateStaticParams() {
  return SETS.flatMap((s) => Object.values(s.data).flatMap((a) => lensesOf(a).map((l) => ({ dataset: s.slug, ticker: a.company.ticker.toLowerCase(), lens: l.key }))));
}

/** Lenses were retired: every chart for a company and topic is on one tab, in three sections. */
export default async function LensPage({ params }: P) {
  const { dataset, ticker } = await params; redirect(`/companies/${ticker}/${dataset}/`);
}
