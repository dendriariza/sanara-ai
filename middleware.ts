import { NextResponse, type NextRequest } from "next/server";
import { createServerClient } from "@supabase/ssr";

// Access policy:
//   /admin/*  -> role analyst or admin
//   /ask/*    -> any signed-in user
//   else      -> public
// Session cookies are refreshed on every matched request so server components see a live session.

const STAFF = new Set(["analyst", "admin"]);

export async function middleware(req: NextRequest) {
  let res = NextResponse.next({ request: req });
  const sb = createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookies: {
        getAll: () => req.cookies.getAll(),
        setAll: (list) => {
          list.forEach(({ name, value }) => req.cookies.set(name, value));
          res = NextResponse.next({ request: req });
          list.forEach(({ name, value, options }) => res.cookies.set(name, value, options));
        },
      },
    },
  );

  const { data: { user } } = await sb.auth.getUser();
  const path = req.nextUrl.pathname;
  const needsStaff = path.startsWith("/admin");
  const needsUser = needsStaff || path.startsWith("/ask");

  if (needsUser && !user) {
    const url = req.nextUrl.clone();
    url.pathname = "/login";
    url.searchParams.set("next", path);
    return NextResponse.redirect(url);
  }
  if (needsStaff && user) {
    const { data } = await sb.from("profiles").select("role").eq("user_id", user.id).maybeSingle();
    if (!STAFF.has(data?.role ?? "viewer")) {
      const url = req.nextUrl.clone();
      url.pathname = "/403";
      url.search = "";
      return NextResponse.rewrite(url, { status: 403 });
    }
  }
  return res;
}

export const config = {
  matcher: ["/admin/:path*", "/ask/:path*", "/login", "/auth/:path*"],
};
