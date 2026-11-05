import { Page } from "@/components/Chrome";
import { currentUser } from "@/lib/supabase/server";
import AskClient from "./AskClient";

export const dynamic = "force-dynamic";

export default async function Ask() {
  const user = await currentUser();
  const staff = user?.role === "analyst" || user?.role === "admin";
  return (
    <Page active="Ask">
      <div className="pagehead">
        <div>
          <div className="kicker">Sanara.AI</div>
          <h1>Ask the evidence base</h1>
          <p className="lede">
            Answers come only from qualified observations — values approved by a SANARA reviewer, each tied to a report page
            and a verbatim quote. If the evidence does not cover a question, the answer says so.
          </p>
        </div>
        <div className="meta">
          Signed in as <span className="mono">{user?.email}</span><br />
          {staff ? "Staff: unreviewed page text may also be retrieved, marked as such" : "Qualified observations only"}
        </div>
      </div>
      <AskClient staff={staff} />
    </Page>
  );
}
