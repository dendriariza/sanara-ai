import { redirect } from "next/navigation";
import { Page } from "@/components/Chrome";
import { GpfStaff } from "@/components/GpfStaff";
import { currentUser } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";
export const metadata = { title: "Green Project Financing pilot — Sanara Intelligence", robots: { index: false } };

/** Staff only. The middleware already limits /admin to analysts and admins; the check is repeated here so the page never renders without it. */
export default async function GpfStaffPage({ searchParams }: { searchParams: Promise<{ c?: string }> }) {
  const { c } = await searchParams;
  const user = await currentUser();
  if (!user) redirect("/login?next=/admin/datasets/green-project-financing/");
  if (user.role !== "analyst" && user.role !== "admin") redirect("/403");
  return <Page active="Admin"><GpfStaff company={c} /></Page>;
}
