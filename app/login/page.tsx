import { Suspense } from "react";
import { Page } from "@/components/Chrome";
import LoginForm from "./LoginForm";

export const dynamic = "force-dynamic";

export default function Login() {
  return (
    <Page active="">
      <div className="pagehead">
        <div>
          <div className="kicker">Sign in</div>
          <h1>SANARA Intelligence</h1>
          <p className="lede">Enter your email and we will send a one-time sign-in link. No password.</p>
        </div>
      </div>
      <div className="section" style={{ maxWidth: 440 }}>
        <Suspense><LoginForm /></Suspense>
      </div>
    </Page>
  );
}
