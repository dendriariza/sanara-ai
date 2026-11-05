"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { supabaseBrowser } from "@/lib/supabase/browser";

/** Client-side session chip so public pages stay statically cached (no cookie read on the server). */
export default function UserChip() {
  const [state, setState] = useState<{ email: string; role: string } | null | undefined>(undefined);
  useEffect(() => {
    const sb = supabaseBrowser();
    let alive = true;
    (async () => {
      const { data: { user } } = await sb.auth.getUser();
      if (!alive) return;
      if (!user) { setState(null); return; }
      const { data } = await sb.from("profiles").select("role").eq("user_id", user.id).maybeSingle();
      setState({ email: user.email ?? "", role: data?.role ?? "viewer" });
    })();
    return () => { alive = false; };
  }, []);
  if (state === undefined) return <span style={{ width: 60 }} />;
  if (state === null) return <Link href="/login">Sign in</Link>;
  const staff = state.role === "analyst" || state.role === "admin";
  return (
    <span style={{ display: "inline-flex", gap: 14, alignItems: "center" }}>
      {staff && <Link href="/admin">Admin</Link>}
      <span className="mono" style={{ fontSize: 12, color: "var(--ink-3)" }}>{state.email}</span>
      <form action="/auth/signout" method="post" style={{ display: "inline" }}>
        <button type="submit" style={{ font: "inherit", fontFamily: "var(--sans)", fontSize: 13, background: "none", border: 0, color: "var(--ink-2)", cursor: "pointer", padding: 0 }}>Sign out</button>
      </form>
    </span>
  );
}
