"use client";
import { useState } from "react";
import { useSearchParams } from "next/navigation";
import { supabaseBrowser } from "@/lib/supabase/browser";

export default function LoginForm() {
  const params = useSearchParams();
  const next = params.get("next") || "/";
  const [email, setEmail] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [msg, setMsg] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) { setState("error"); setMsg("Enter a valid email address."); return; }
    setState("sending");
    const sb = supabaseBrowser();
    const { error } = await sb.auth.signInWithOtp({
      email,
      options: { emailRedirectTo: `${window.location.origin}/auth/callback?next=${encodeURIComponent(next)}` },
    });
    if (error) { setState("error"); setMsg(error.message); return; }
    setState("sent");
  }

  if (state === "sent") {
    return (
      <p style={{ fontSize: 16 }}>
        Link sent to <span className="mono">{email}</span>. Open it on this device; it signs you in and returns you here.
        The link expires in one hour.
      </p>
    );
  }
  return (
    <form onSubmit={submit} style={{ display: "grid", gap: 10 }}>
      <label className="kicker" htmlFor="email">Email</label>
      <input id="email" type="email" value={email} onChange={(e) => { setEmail(e.target.value); setState("idle"); }}
        autoComplete="email" required
        style={{ font: "inherit", padding: "8px 10px", border: "1px solid var(--rule-strong)", borderRadius: 2, background: "var(--paper)" }} />
      {state === "error" && <div style={{ fontFamily: "var(--sans)", fontSize: 13, color: "var(--tier-d)" }}>{msg}</div>}
      <button type="submit" disabled={state === "sending"}
        style={{ font: "inherit", fontFamily: "var(--sans)", fontWeight: 600, padding: "9px 14px", background: "var(--ink)", color: "var(--paper)", border: 0, borderRadius: 2, cursor: "pointer", justifySelf: "start" }}>
        {state === "sending" ? "Sending…" : "Send sign-in link"}
      </button>
      <p style={{ fontFamily: "var(--sans)", fontSize: 12, color: "var(--ink-3)", marginTop: 6 }}>
        Access to the admin area requires an analyst or admin role assigned by SANARA.
      </p>
    </form>
  );
}
