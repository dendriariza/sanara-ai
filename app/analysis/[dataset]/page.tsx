import { redirect } from "next/navigation";
import { SETS } from "@/lib/analysisData";

export function generateStaticParams() { return SETS.map((s) => ({ dataset: s.slug })); }

/** A dataset's analyses are listed on the Analysis page. */
export default function DatasetAnalyses() { redirect("/analysis/"); }
