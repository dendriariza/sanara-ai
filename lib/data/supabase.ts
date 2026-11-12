import { createClient } from "@supabase/supabase-js";
import type { DataProvider } from "../types";

function client() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY ?? process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (!url || !key) throw new Error("Supabase env vars missing (see .env.example)");
  return createClient(url, key, { auth: { persistSession: false } });
}

export function supabaseProvider(): DataProvider {
  const sb = client();
  const q = async <T,>(p: PromiseLike<{ data: T | null; error: any }>): Promise<T> => {
    const { data, error } = await p;
    if (error) throw error;
    return (data ?? ([] as unknown as T)) as T;
  };
  return {
    listIssuers: () => q(sb.from("issuers").select("*").order("ticker")),
    listFinancials: async (t) => {
      try { return await q(sb.from("company_financials").select("*").eq("ticker", t).order("fiscal_year", { ascending: false })); }
      catch { return []; }   // the section is optional: never let it break the company page
    },
    getIssuer: async (t) => {
      const rows = await q<any[]>(sb.from("issuers").select("*").eq("ticker", t).limit(1));
      return rows[0] ?? null;
    },
    listDocuments: (t) => {
      let s = sb.from("documents").select("*").order("fiscal_year", { ascending: false });
      if (t) s = s.eq("ticker", t);
      return q(s);
    },
    listIndicators: () => q(sb.from("indicators").select("*").order("sort_order")),
    listObservations: (t) =>
      q(sb.from("v_observations_current").select("*").eq("ticker", t).eq("is_sample", false)),
    listAssessments: (t) =>
      q(sb.from("assessments").select("*").eq("ticker", t).eq("status", "published")),
    listMethodologyVersions: () =>
      q(sb.from("methodology_versions").select("*").order("effective_from", { ascending: false })),
    stats: async () => {
      const issuers = await q<any[]>(sb.from("issuers").select("coverage_status"));
      const docs = await q<any[]>(sb.from("documents").select("page_count"));
      const obs = await q<any[]>(
        sb.from("v_observations_current").select("quote_verified").eq("is_sample", false),
      );
      return {
        issuers_covered: issuers.filter((i) => i.coverage_status === "covered").length,
        issuers_in_progress: issuers.filter((i) => i.coverage_status === "in_progress").length,
        universe: issuers.length,
        documents: docs.length,
        pages: docs.reduce((s, d) => s + (d.page_count ?? 0), 0),
        observations: obs.length,
        observations_verified: obs.filter((o) => o.quote_verified).length,
        sample_mode: false,
      };
    },
  };
}
