import { supabaseServer } from "@/lib/supabase/server";

export type Evidence = {
  obs_id: string; ticker: string; indicator_id: string; period_fy: number;
  value_num: number | null; value_text: string | null; value_bool: boolean | null;
  unit: string | null; doc_id: string; page: number; quote: string; scope_note: string | null; score: number;
  label?: string | null; disclosure_status?: string | null; review_state?: "reviewed" | "unreviewed" | null;
};
export const isUnreviewed = (e: Evidence) => e.review_state === "unreviewed";
export type PageHit = { doc_id: string; page: number; ticker: string; fiscal_year: number; excerpt: string; score: number };

const VOYAGE_MODEL = process.env.VOYAGE_MODEL || "voyage-4-large";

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

/** Detect which issuers a question is about. Returns ALL plausible tickers: an explicit code, or any issuer whose current
 *  or former name shares a distinctive word with the question ("adaro" -> ADRO (former name) and ADMR). The caller filters
 *  by the whole set and falls back to unfiltered search, so a wrong guess can never produce a false refusal. */
export async function detectTickers(q: string): Promise<string[]> {
  const sb = await supabaseServer();
  const { data } = await sb.from("issuers").select("ticker, name, former_name, aliases");
  if (!data) return [];
  const upper = q.toUpperCase();
  const explicit = data.filter((i) => new RegExp(`\\b${i.ticker}\\b`).test(upper)).map((i) => i.ticker);
  if (explicit.length) return explicit;
  // short names as whole words ("BRI" must not match "BRIS"); longest alias wins when several issuers share a word
  const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const aliasHits: { t: string; len: number }[] = [];
  for (const i of data as any[]) for (const a of (i.aliases ?? []) as string[])
    if (new RegExp(`(^|[^\\p{L}\\p{N}])${esc(a)}([^\\p{L}\\p{N}]|$)`, "iu").test(q)) aliasHits.push({ t: i.ticker, len: a.length });
  if (aliasHits.length) {
    const best = Math.max(...aliasHits.map((h) => h.len));
    return [...new Set(aliasHits.filter((h) => h.len === best).map((h) => h.t))];
  }
  const lower = q.toLowerCase();
  const stop = new Set(["pt", "tbk", "persero", "indonesia", "bank", "the", "of", "international", "group", "resources", "energy", "tambang"]);
  const hits = new Set<string>();
  for (const i of data) {
    for (const nm of [i.name, i.former_name].filter(Boolean) as string[]) {
      const words = nm.toLowerCase().replace(/[().,]/g, " ").split(/\s+/).filter((w) => w.length >= 5 && !stop.has(w));
      if (words.some((w) => lower.includes(w))) hits.add(i.ticker);
    }
  }
  return [...hits];
}

/** Back-compat single-ticker helper (first candidate). */
export async function detectTicker(q: string): Promise<string | null> {
  const t = await detectTickers(q); return t[0] ?? null;
}

/** Retrieve evidence for a question. Vector path when VOYAGE_API_KEY is set and rows are embedded; full-text otherwise.
 *  Runs as the signed-in caller, so RLS decides what is visible. */
export async function retrieve(q: string, opts: { k?: number; pages?: boolean } = {}) {
  const k = opts.k ?? 12;
  const sb = await supabaseServer();
  const tickers = await detectTickers(q);
  const emb = await embedQuery(q);
  let method: "vector" | "fulltext" = "fulltext";
  let evidence: Evidence[] = [];
  let ticker: string | null = null;

  // try each candidate ticker, then unfiltered
  const scopes: (string | null)[] = [...tickers, null];
  for (const t of scopes) {
    if (emb) {
      const { data } = await sb.rpc("match_observations", { query_embedding: emb as any, p_ticker: t, k });
      if (data && data.length) { evidence = data as Evidence[]; method = "vector"; ticker = t; break; }
    }
    const { data } = await sb.rpc("search_observations", { q, p_ticker: t, k });
    if (data && data.length) { evidence = data as Evidence[]; method = "fulltext"; ticker = t; break; }
  }
  if (!ticker && evidence.length) ticker = evidence[0].ticker;
  if (!ticker && tickers.length === 1) ticker = tickers[0];

  let pages: PageHit[] = [];
  if (opts.pages) {
    const r = emb
      ? await sb.rpc("match_pages", { query_embedding: emb as any, p_ticker: ticker, k: 6 })
      : await sb.rpc("search_pages", { q, p_ticker: ticker, k: 6 });
    pages = (r.data ?? []) as PageHit[];
  }
  const knowledge = await retrieveKnowledge(sb, q);
  return { ticker, candidates: tickers, method, evidence, pages, knowledge };
}

export type Knowledge = { slug: string; title: string; body: string; score: number };

async function retrieveKnowledge(sb: any, q: string, k = 3): Promise<Knowledge[]> {
  const { data } = await sb.rpc("search_knowledge", { q, k });
  return (data ?? []) as Knowledge[];
}
