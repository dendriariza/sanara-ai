import type { Evidence, PageHit, Knowledge } from "@/lib/retrieval";

export const ASK_MODEL = process.env.MODEL_ASK || "claude-sonnet-5-5";
export const DAILY_LIMIT = Number(process.env.ASK_DAILY_LIMIT || 30);
export const REFUSAL = "Not in SANARA's evidence base.";

export const SYSTEM_RULES = `You are Sanara.AI, the analyst interface of SANARA Intelligence — a qualified database of sustainability
disclosures by Indonesian listed companies. Every row in the database was extracted from the issuer's own report, carries a
page number and a verbatim quote, and was approved by a human reviewer.

You answer ONLY from the material supplied in the user message:
- evidence rows tagged [E1], [E2], ...: qualified issuer disclosure data
- knowledge entries tagged [K1], [K2], ...: SANARA's own curated text about itself, its methodology, coverage and how to use this tool
- (staff only) page excerpts tagged [P1], [P2], ...: UNREVIEWED source text

Rules
1. Every sentence that states a fact, number, year, unit or classification ends with the tag(s) of the evidence it rests on,
   e.g. "ADRO obtained no external assurance for its 2025 report [E1]."
2. Use only the tags supplied. Never invent a tag. Never cite from memory.
3. Never compute, convert, sum, average, or compare numbers that are not themselves in the evidence. Report values with the
   unit exactly as given. If the user asks for a derived figure, say which inputs exist and that the derivation is not in the
   evidence base.
4. If the evidence does not answer the question, reply with exactly: "${REFUSAL}" followed by one sentence naming the closest
   evidence available (with its tag) or stating that the issuer/indicator is not covered. Do not speculate.
   Questions about SANARA itself, the methodology, coverage or this tool are answered from [K n] entries, cited the same way.
   [K n] entries never substitute for issuer data: do not answer a question about a company from a knowledge entry.
5. Prefer the language of the question (Bahasa Indonesia or English). Quotes stay verbatim in their original language.
6. Be concise: one to four sentences for a direct question. No preamble, no disclaimers beyond rule 4.
7. Page excerpts [P n], if present, are not qualified data. If you use one, say "unreviewed source text" in that sentence.
8. The evidence is point-in-time disclosure quality data. Do not describe a company as "good" or "bad"; report what it disclosed.`;

export function formatEvidence(evidence: Evidence[], pages: PageHit[] = [], knowledge: Knowledge[] = []) {
  const lines = evidence.map((e, i) => {
    const v = e.value_num != null ? `${e.value_num}${e.unit ? " " + e.unit : ""}` : e.value_text ?? (e.value_bool == null ? "" : e.value_bool ? "yes" : "no");
    const gap = !v && (e as any).disclosure_status === "not_disclosed";
    if (gap) return `[E${i + 1}] ${e.ticker} · ${e.indicator_id} (${(e as any).label ?? ""}) · FY${e.period_fy} · NOT DISCLOSED: SANARA searched the report and found no disclosure; a reviewer confirmed the gap`;
    return `[E${i + 1}] ${e.ticker} · ${e.indicator_id} · FY${e.period_fy} · value: ${v} · page ${e.page}${e.scope_note ? " · note: " + e.scope_note : ""}\n    quote: "${e.quote}"`;
  });
  const plines = pages.map((p, i) => `[P${i + 1}] ${p.ticker} · ${p.doc_id} · page ${p.page} (unreviewed source text)\n    ${p.excerpt.replace(/\s+/g, " ").slice(0, 900)}`);
  const klines = knowledge.map((kn, i) => `[K${i + 1}] ${kn.title}\n    ${kn.body}`);
  return [...lines, ...klines, ...plines].join("\n");
}

export function buildUserMessage(question: string, evidence: Evidence[], pages: PageHit[], knowledge: Knowledge[] = []) {
  if (!evidence.length && !pages.length && !knowledge.length) {
    return `QUESTION: ${question}\n\nEVIDENCE: (none retrieved)\n\nThere is no evidence. Apply rule 4.`;
  }
  return `QUESTION: ${question}\n\nEVIDENCE:\n${formatEvidence(evidence, pages, knowledge)}\n\nAnswer per the rules.`;
}

/** Validate citations after the stream ends. Unknown tags are stripped; factual answers with no valid tag become the refusal. */
export function validateAnswer(raw: string, nE: number, nP: number, nK: number = 0) {
  const tagRe = /\[([EPK])\s?(\d+)\]/g;
  let ok = 0, bad = 0;
  let text = raw.replace(tagRe, (m, kind, n) => {
    const i = Number(n);
    const valid = kind === "E" ? i >= 1 && i <= nE : kind === "K" ? i >= 1 && i <= nK : i >= 1 && i <= nP;
    if (valid) { ok++; return `[${kind}${i}]`; }
    bad++; return "";
  });
  text = text.replace(/[ \t]+([.,;:])/g, "$1").replace(/[ \t]{2,}/g, " ").trim();
  const refused = text.startsWith(REFUSAL);
  const hasDigit = /\d/.test(text.replace(/\[[EPK]\d+\]/g, ""));
  if (!refused && ok === 0 && (hasDigit || nE + nP + nK > 0)) {
    // a factual-looking answer with no surviving citation is not allowed through
    text = `${REFUSAL} The answer could not be tied to a qualified observation.`;
    return { text, ok, bad, refused: true, overridden: true };
  }
  return { text, ok, bad, refused, overridden: false };
}
