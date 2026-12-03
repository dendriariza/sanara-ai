import { redirect } from "next/navigation";
import { SETS } from "@/lib/analysisData";

export function generateStaticParams() { return SETS.map((s) => ({ dataset: s.slug })); }

/** A dataset's analyses are now its topic page. */
export default async function DatasetAnalyses({ params }: { params: Promise<{ dataset: string }> }) {
  const { dataset } = await params; redirect(`/topics/${dataset}/`);
}
