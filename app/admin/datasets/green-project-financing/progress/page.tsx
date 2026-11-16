import { redirect } from "next/navigation";
import { GpfProgress } from "@/components/GpfProgress";
import { DATASETS } from "@/lib/datasets";
import { currentUser } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";
export const metadata = { title: "Green Project Financing: progress and definitions — Sanara Intelligence", robots: { index: false } };

/** Staff only: pilot stages, datapoint definitions and document status. The role check repeats the middleware's. */
export default async function GpfProgressPage() {
  const user = await currentUser();
  if (!user) redirect("/login?next=/admin/datasets/green-project-financing/progress/");
  if (user.role !== "analyst" && user.role !== "admin") redirect("/403");
  return <GpfProgress d={DATASETS.find((x) => x.slug === "green-project-financing")!} />;
}
