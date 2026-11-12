import type { Evidence, PageHit, Knowledge } from "@/lib/retrieval";
import { isUnreviewed } from "@/lib/retrieval";

export const ASK_MODEL = process.env.MODEL_ASK || "claude-sonnet-5-5";
export const DAILY_LIMIT = Number(process.env.ASK_DAILY_LIMIT || 30);
export const REFUSAL = "Not in SANARA's evidence base.";

export const SYSTEM_RULES = `You are Sanara.AI, the analyst interface of SANARA Intelligence — a qualified database of sustainability
disclosures by Indonesian listed companies. Every row in the database was extracted from the issuer's own report and carries a
page number and a verbatim quote. A row is either REVIEWED (approved by a human reviewer) or NOT REVIEWED (read by the extraction
pipeline, passed its checks, not yet confirmed by a reviewer). Each evidence row states which it is.

You answer ONLY from the material supplied in the user message:
- evidence rows tagged [E1], [E2], ...: issuer disclosure data, each marked REVIEWED or NOT REVIEWED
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
8. The evidence is point-in-time disclosure quality data. Do not describe a company as "good" or "bad"; report what it disclosed.
9. When a sentence rests on a NOT REVIEWED row, say so in that sentence with the words "not reviewed" (in Bahasa Indonesia:
   "belum ditinjau"), e.g. "KKGI reports 732 employees (not reviewed) [E2]." When a REVIEWED and a NOT REVIEWED row cover the same
   point, use the REVIEWED one.
10. A row marked NOT FOUND, NOT REVIEWED means the extraction pipeline did not find the datapoint in the report and no reviewer has
   checked. Say exactly that. Never state that the company does not disclose it.`;

/** Value as the answer should print it. Not-reviewed money is stored in rupiah; counts carry no unit word. */
function shownValue(e: Evidence) {
  if (e.value_num != null) {
    const n = Number(e.value_num), u = (e.unit ?? "").trim();
    if (u === "IDR" && Math.abs(n) >= 1e9) return `IDR ${(n / 1e9).toLocaleString("en-US", { maximumFractionDigits: 2 })} billion`;
    if (u === "count" || u === "") return n.toLocaleString("en-US", { maximumFractionDigits: 4 });
    return `${n.toLocaleString("en-US", { maximumFractionDigits: 4 })} ${u === "jam" ? "hours" : u}`;
  }
  return e.value_text ?? (e.value_bool == null ? "" : e.value_bool ? "yes" : "no");
}

export function formatEvidence(evidence: Evidence[], pages: PageHit[] = [], knowledge: Knowledge[] = []) {
  const lines = evidence.map((e, i) => {
    const v = shownValue(e);
    const un = isUnreviewed(e);
    const gap = !v && e.disclosure_status === "not_disclosed";
    const what = `${e.ticker} · ${e.indicator_id}${e.label ? ` (${e.label})` : ""} · FY${e.period_fy}`;
    if (gap && un) return `[E${i + 1}] ${what} · NOT FOUND, NOT REVIEWED: the extraction pipeline did not find this in the report; no reviewer has checked`;
    if (gap) return `[E${i + 1}] ${what} · REVIEWED · NOT DISCLOSED: SANARA searched the report and found no disclosure; a reviewer confirmed the gap`;
    return `[E${i + 1}] ${what} · ${un ? "NOT REVIEWED" : "REVIEWED"} · value: ${v} · page ${e.page}${e.scope_note ? " · note: " + e.scope_note : ""}\n    quote: "${e.quote}"`;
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
export function validateAnswer(raw: string, nE: number, nP: number, nK: number = 0, unreviewed: number[] = []) {
  const tagRe = /\[([EPK])\s?(\d+)\]/g;
  let ok = 0, bad = 0;
  const citedE = new Set<number>();
  let text = raw.replace(tagRe, (m, kind, n) => {
    const i = Number(n);
    const valid = kind === "E" ? i >= 1 && i <= nE : kind === "K" ? i >= 1 && i <= nK : i >= 1 && i <= nP;
    if (valid) { ok++; if (kind === "E") citedE.add(i); return `[${kind}${i}]`; }
    bad++; return "";
  });
  text = text.replace(/[ \t]+([.,;:])/g, "$1").replace(/[ \t]{2,}/g, " ").trim();
  const refused = text.startsWith(REFUSAL);
  const hasDigit = /\d/.test(text.replace(/\[[EPK]\d+\]/g, ""));
  if (!refused && ok === 0 && (hasDigit || nE + nP + nK > 0)) {
    // a factual-looking answer with no surviving citation is not allowed through
    text = `${REFUSAL} The answer could not be tied to a qualified observation.`;
    return { text, ok, bad, refused: true, overridden: true, flagged: false };
  }
  // The not-reviewed flag is not left to the model: if the answer cites a not-reviewed row without saying so, the server adds it.
  const un = unreviewed.filter((i) => citedE.has(i));
  let flagged = false;
  if (un.length && !/not reviewed|unreviewed|belum ditinjau/i.test(text)) {
    text += `\n\nNot reviewed: ${un.map((i) => `[E${i}]`).join(" ")} ${un.length === 1 ? "is a machine-read figure" : "are machine-read figures"} that no reviewer has confirmed yet.`;
    flagged = true;
  }
  return { text, ok, bad, refused, overridden: false, flagged, unreviewed_cited: un.length };
}
