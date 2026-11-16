import { notFound, redirect } from "next/navigation";
import an from "@/lib/gpf/analysis.json";

export function generateStaticParams() { return an.lenses.map((l) => ({ lens: l.key })); }

/** Earlier address of the lens pages, before analyses were listed by company. */
export default async function OldLens({ params }: { params: Promise<{ lens: string }> }) {
  const { lens } = await params;
  if (!an.lenses.some((l) => l.key === lens)) notFound();
  redirect(`/analysis/green-project-financing/bmri/${lens}/`);
}
