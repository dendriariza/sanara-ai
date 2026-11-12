import { NextResponse, type NextRequest } from "next/server";
import { currentUser } from "@/lib/supabase/server";
import { retrieve } from "@/lib/retrieval";

export const dynamic = "force-dynamic";

/** Staff-only retrieval test: /api/retrieve?q=ADRO assurance  — shows exactly what the chat will be given. */
export async function GET(req: NextRequest) {
  const user = await currentUser();
  if (!user || !["analyst", "admin"].includes(user.role)) return NextResponse.json({ error: "forbidden" }, { status: 403 });
  const q = req.nextUrl.searchParams.get("q")?.trim();
  if (!q) return NextResponse.json({ error: "add ?q=your question" }, { status: 400 });
  const r = await retrieve(q, { pages: req.nextUrl.searchParams.get("pages") === "1" });
  return NextResponse.json({
    question: q, ticker_detected: r.ticker, method: r.method, n: r.evidence.length,
    evidence: r.evidence.map((e) => ({
      score: Number(e.score?.toFixed?.(3) ?? e.score), ticker: e.ticker, indicator: e.indicator_id, fy: e.period_fy,
      value: e.value_num ?? e.value_text ?? e.value_bool, unit: e.unit, page: e.page, quote: e.quote, review_state: e.review_state ?? "reviewed",
    })),
    pages: r.pages.map((p) => ({ score: p.score, doc: p.doc_id, page: p.page, excerpt: p.excerpt.slice(0, 240) })),
  });
}
