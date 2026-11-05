import { supabaseServer } from "@/lib/supabase/server";

export type Evidence = {
  obs_id: string; ticker: string; indicator_id: string; period_fy: number;
  value_num: number | null; value_text: string | null; value_bool: boolean | null;
  unit: string | null; doc_id: string; page: number; quote: string; scope_note: string | null; score: number;
};
export type PageHit = { doc_id: string; page: number; ticker: string; fiscal_year: number; excerpt: string; score: number };

const VOYAGE_MODEL = process.env.VOYAGE_MODEL || "voyage-3.5";

async function embedQuery(q: string): Promise<number[] | null> {
  const key = process.env.VOYAGE_API_KEY;
  if (!key) return null;
  const r = await fetch("https://api.voyageai.com/v1/embeddings", {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
    body: JSON.stringify({ input: [q], model: VOYAGE_MODEL, input_type: "query", output_dimension: 1024 }),
  });
  if (!r.ok) return null;
  const j = await r.json();
  return j?.data?.[0]?.embedding ?? null;
}

/** Detect a ticker the question is about: explicit 4-letter code, or issuer name / former name words. */
export async function detectTicker(q: string): Promise<string | null> {
  const sb = await supabaseServer();
  const { data } = await sb.from("issuers").select("ticker, name, former_name");
  if (!data) return null;
  const upper = q.toUpperCase();
  for (const i of data) if (new RegExp(`\\b${i.ticker}\\b`).test(upper)) return i.ticker;
  const lower = q.toLowerCase();
  const stop = new Set(["pt", "tbk", "persero", "indonesia", "bank", "the", "of"]);
  for (const i of data) {
    for (const nm of [i.name, i.former_name].filter(Boolean) as string[]) {
      const words = nm.toLowerCase().replace(/[().,]/g, " ").split(/\s+/).filter((w) => w.length > 3 && !stop.has(w));
      if (words.length && words.slice(0, 2).every((w) => lower.includes(w))) return i.ticker;
      if (words[0] && words[0].length >= 5 && lower.includes(words[0])) return i.ticker;
    }
  }
  return null;
}

/** Retrieve evidence for a question. Vector path when VOYAGE_API_KEY is set and rows are embedded; full-text otherwise.
 *  Runs as the signed-in caller, so RLS decides what is visible. */
export async function retrieve(q: string, opts: { k?: number; pages?: boolean } = {}) {
  const k = opts.k ?? 12;
  const sb = await supabaseServer();
  const ticker = await detectTicker(q);
  const emb = await embedQuery(q);
  let method: "vector" | "fulltext" = "fulltext";
  let evidence: Evidence[] = [];
  if (emb) {
    const { data } = await sb.rpc("match_observations", { query_embedding: emb as any, p_ticker: ticker, k });
    if (data && data.length) { evidence = data as Evidence[]; method = "vector"; }
  }
  if (!evidence.length) {
    const { data } = await sb.rpc("search_observations", { q, p_ticker: ticker, k });
    evidence = (data ?? []) as Evidence[];
  }
  let pages: PageHit[] = [];
  if (opts.pages) {
    const r = emb
      ? await sb.rpc("match_pages", { query_embedding: emb as any, p_ticker: ticker, k: 6 })
      : await sb.rpc("search_pages", { q, p_ticker: ticker, k: 6 });
    pages = (r.data ?? []) as PageHit[];
  }
  return { ticker, method, evidence, pages };
}
