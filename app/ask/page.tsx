import { TopBar } from "@/components/Chrome";
import { currentUser } from "@/lib/supabase/server";
import AskClient from "./AskClient";

export const dynamic = "force-dynamic";

export default async function Ask() {
  const user = await currentUser();
  const staff = user?.role === "analyst" || user?.role === "admin";
  return (
    <>
      <TopBar active="Ask" />
      <main className="wrap chat-main">
        <AskClient staff={staff} />
      </main>
    </>
  );
}
