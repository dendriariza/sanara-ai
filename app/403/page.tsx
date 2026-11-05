import { Page } from "@/components/Chrome";

export default function Forbidden() {
  return (
    <Page active="">
      <div className="pagehead">
        <div>
          <div className="kicker">403</div>
          <h1>This area is for SANARA analysts and admins</h1>
          <p className="lede">You are signed in, but your account does not have the role required. Ask a SANARA admin to assign one.</p>
        </div>
      </div>
    </Page>
  );
}
