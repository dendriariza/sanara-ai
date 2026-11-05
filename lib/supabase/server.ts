import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";

/** Supabase client for server components and route handlers (cookie-based session, publishable key, RLS applies). */
export async function supabaseServer() {
  const store = await cookies();
  return createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookies: {
        getAll: () => store.getAll(),
        setAll: (list) => {
          try {
            list.forEach(({ name, value, options }) => store.set(name, value, options));
          } catch {
            // called from a server component: cookies are read-only there; middleware refreshes them
          }
        },
      },
    },
  );
}

export type Role = "viewer" | "contributor" | "analyst" | "admin";

export async function currentUser(): Promise<{ id: string; email: string | null; role: Role } | null> {
  const sb = await supabaseServer();
  const { data: { user } } = await sb.auth.getUser();
  if (!user) return null;
  const { data } = await sb.from("profiles").select("role").eq("user_id", user.id).maybeSingle();
  return { id: user.id, email: user.email ?? null, role: (data?.role as Role) ?? "viewer" };
}
