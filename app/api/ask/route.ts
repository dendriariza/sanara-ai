import { NextResponse, type NextRequest } from "next/server";
import Anthropic from "@anthropic-ai/sdk";
import { createClient } from "@supabase/supabase-js";
import { currentUser } from "@/lib/supabase/server";
import { retrieve } from "@/lib/retrieval";
import { ASK_MODEL, DAILY_LIMIT, REFUSAL, SYSTEM_RULES, buildUserMessage, validateAnswer } from "@/lib/ask";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

function admin() {
  return createClient(process.env.NEXT_PUBLIC_SUPABASE_URL!, process.env.SUPABASE_SERVICE_ROLE_KEY!, { auth: { persistSession: false } });
}

/** POST { question } -> SSE-like stream: "meta" JSON line, then text deltas, then "final" JSON line. */
export async function POST(req: NextRequest) {
  const user = await currentUser();
  if (!user) return NextResponse.json({ error: "sign in required" }, { status: 401 });
  const { question } = await req.json().catch(() => ({ question: "" }));
  const q = String(question ?? "").trim();
  if (q.length < 3 || q.length > 600) return NextResponse.json({ error: "question must be 3–600 characters" }, { status: 400 });
  if (!process.env.ANTHROPIC_API_KEY) return NextResponse.json({ error: "ANTHROPIC_API_KEY not configured" }, { status: 500 });

  const db = admin();
  const { data: used } = await db.rpc("questions_today", { p_user: user.id });
  if ((used ?? 0) >= DAILY_LIMIT) return NextResponse.json({ error: `daily limit of ${DAILY_LIMIT} questions reached` }, { status: 429 });

  const staff = user.role === "analyst" || user.role === "admin";
  const t0 = Date.now();
  const r = await retrieve(q, { k: 12, pages: staff });
  const evidence = r.evidence, pages = staff ? r.pages : [], knowledge = r.knowledge;

  const meta = {
    type: "meta", ticker: r.ticker, candidates: r.candidates, method: r.method,
    evidence: evidence.map((e, i) => ({
      tag: `E${i + 1}`, obs_id: e.obs_id, ticker: e.ticker, indicator_id: e.indicator_id, fy: e.period_fy,
      value: e.value_num ?? e.value_text ?? e.value_bool, unit: e.unit, page: e.page, quote: e.quote, doc_id: e.doc_id,
      reviewed: e.review_state !== "unreviewed",
    })),
    pages: pages.map((p, i) => ({ tag: `P${i + 1}`, doc_id: p.doc_id, page: p.page, ticker: p.ticker })),
    knowledge: knowledge.map((kn, i) => ({ tag: `K${i + 1}`, slug: kn.slug, title: kn.title })),
  };

  const anthropic = new Anthropic();
  const encoder = new TextEncoder();
  let raw = "", inTok = 0, outTok = 0;

  const stream = new ReadableStream({
    async start(controller) {
      controller.enqueue(encoder.encode(JSON.stringify(meta) + "\n"));
      try {
        if (!evidence.length && !pages.length && !knowledge.length) {
          const who = r.candidates.length ? r.candidates.join("/") : null;
          raw = `${REFUSAL} ${who ? `${who} has no data matching this question yet.` : "No covered issuer or SANARA topic matched this question."}`;
          controller.enqueue(encoder.encode(JSON.stringify({ type: "delta", text: raw }) + "\n"));
        } else {
          const s = anthropic.messages.stream({
            model: ASK_MODEL, max_tokens: 1400,
            system: [{ type: "text", text: SYSTEM_RULES, cache_control: { type: "ephemeral" } }],
            messages: [{ role: "user", content: buildUserMessage(q, evidence, pages, knowledge) }],
          });
          for await (const ev of s) {
            if (ev.type === "content_block_delta" && ev.delta.type === "text_delta") {
              raw += ev.delta.text;
              controller.enqueue(encoder.encode(JSON.stringify({ type: "delta", text: ev.delta.text }) + "\n"));
            }
          }
          const final = await s.finalMessage();
          inTok = final.usage.input_tokens; outTok = final.usage.output_tokens;
        }
        const unreviewed = evidence.map((e, i) => (e.review_state === "unreviewed" ? i + 1 : 0)).filter(Boolean);
        const v = validateAnswer(raw, evidence.length, pages.length, knowledge.length, unreviewed);
        const latency = Date.now() - t0;
        await db.from("conversations").insert({
          user_id: user.id, role: user.role, question: q, ticker: r.ticker, method: r.method,
          evidence_ids: evidence.map((e) => e.obs_id), page_refs: pages.map((p) => ({ doc_id: p.doc_id, page: p.page })),
          answer: v.text, raw_answer: raw, citations_ok: v.ok, citations_bad: v.bad, refused: v.refused,
          model: ASK_MODEL, input_tokens: inTok, output_tokens: outTok, latency_ms: latency,
        });
        controller.enqueue(encoder.encode(JSON.stringify({ type: "final", text: v.text, citations_ok: v.ok, citations_bad: v.bad, refused: v.refused, overridden: v.overridden, latency_ms: latency }) + "\n"));
      } catch (e: any) {
        controller.enqueue(encoder.encode(JSON.stringify({ type: "error", message: e?.message ?? "failed" }) + "\n"));
      } finally {
        controller.close();
      }
    },
  });
  return new Response(stream, { headers: { "Content-Type": "application/x-ndjson; charset=utf-8", "Cache-Control": "no-store" } });
}
