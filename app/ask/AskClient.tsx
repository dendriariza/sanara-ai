"use client";
import { useRef, useState } from "react";
import Link from "next/link";

type Ev = { tag: string; obs_id: string; ticker: string; indicator_id: string; fy: number; value: any; unit: string | null; page: number; quote: string; doc_id: string };
type Pg = { tag: string; doc_id: string; page: number; ticker: string };
type Kn = { tag: string; slug: string; title: string };

const EXAMPLES = [
  "Did ADRO obtain external assurance for its 2025 sustainability report?",
  "Berapa limbah B3 yang dihasilkan ADRO pada 2025?",
  "What was ADRO's social investment in 2025?",
  "How many female employees did ADRO report for 2025?",
  "What is SANARA Intelligence and how does it assess disclosure?",
];

export default function AskClient({ staff }: { staff: boolean }) {
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [text, setText] = useState("");
  const [ev, setEv] = useState<Ev[]>([]);
  const [pg, setPg] = useState<Pg[]>([]);
  const [kn, setKn] = useState<Kn[]>([]);
  const [meta, setMeta] = useState<{ ticker: string | null; method: string } | null>(null);
  const [final, setFinal] = useState<any>(null);
  const [err, setErr] = useState("");
  const abort = useRef<AbortController | null>(null);

  async function ask(question: string) {
    const qq = question.trim();
    if (qq.length < 3) { setErr("Ask a fuller question."); return; }
    setErr(""); setBusy(true); setText(""); setEv([]); setPg([]); setKn([]); setMeta(null); setFinal(null);
    abort.current?.abort(); abort.current = new AbortController();
    try {
      const res = await fetch("/api/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: qq }), signal: abort.current.signal });
      if (!res.ok || !res.body) { const j = await res.json().catch(() => ({})); setErr(j.error || `error ${res.status}`); setBusy(false); return; }
      const reader = res.body.getReader(); const dec = new TextDecoder(); let buf = "";
      while (true) {
        const { value, done } = await reader.read(); if (done) break;
        buf += dec.decode(value, { stream: true });
        let nl;
        while ((nl = buf.indexOf("\n")) >= 0) {
          const line = buf.slice(0, nl); buf = buf.slice(nl + 1);
          if (!line.trim()) continue;
          const m = JSON.parse(line);
          if (m.type === "meta") { setEv(m.evidence); setPg(m.pages); setKn(m.knowledge ?? []); setMeta({ ticker: m.ticker, method: m.method }); }
          else if (m.type === "delta") setText((t) => t + m.text);
          else if (m.type === "final") { setText(m.text); setFinal(m); }
          else if (m.type === "error") setErr(m.message);
        }
      }
    } catch (e: any) { if (e.name !== "AbortError") setErr(e.message); }
    setBusy(false);
  }

  const byTag = new Map<string, Ev>(ev.map((e) => [e.tag, e]));
  const parts = text.split(/(\[[EPK]\d+\])/g);

  return (
    <div style={{ maxWidth: 820 }}>
      <form onSubmit={(e) => { e.preventDefault(); ask(q); }} style={{ display: "flex", gap: 8, marginTop: 22 }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about a covered issuer's disclosure…"
          style={{ flex: 1, font: "inherit", padding: "10px 12px", border: "1px solid var(--rule-strong)", borderRadius: 2, background: "var(--paper)" }} />
        <button type="submit" disabled={busy}
          style={{ font: "inherit", fontFamily: "var(--sans)", fontWeight: 600, padding: "10px 16px", background: "var(--ink)", color: "var(--paper)", border: 0, borderRadius: 2, cursor: "pointer" }}>
          {busy ? "Working…" : "Ask"}
        </button>
      </form>
      {err && <div style={{ fontFamily: "var(--sans)", fontSize: 13, color: "var(--tier-d)", marginTop: 8 }}>{err}</div>}
      {!text && !busy && (
        <div style={{ marginTop: 14, fontFamily: "var(--sans)", fontSize: 13, color: "var(--ink-3)" }}>
          Try: {EXAMPLES.map((x, i) => (
            <button key={i} type="button" onClick={() => { setQ(x); ask(x); }}
              style={{ display: "block", font: "inherit", color: "var(--accent)", background: "none", border: 0, padding: "3px 0", cursor: "pointer", textAlign: "left" }}>{x}</button>
          ))}
        </div>
      )}

      {(text || busy) && (
        <div className="section">
          <div className="note" style={{ fontFamily: "var(--sans)", fontSize: 12, color: "var(--ink-3)" }}>
            {meta ? <>Issuer {meta.ticker ?? "—"} · retrieval {meta.method} · {ev.length} qualified rows{staff && pg.length ? ` · ${pg.length} page excerpts` : ""}</> : "Retrieving…"}
          </div>
          <p style={{ fontSize: 18, lineHeight: 1.55 }}>
            {parts.map((p, i) => {
              const m = p.match(/^\[([EPK])(\d+)\]$/);
              if (!m) return <span key={i}>{p}</span>;
              if (m[1] === "K") { const k = kn[Number(m[2]) - 1]; return <span key={i} className="tag" title={k?.slug}>SANARA · {k?.title ?? "knowledge"}</span>; }
              const e = byTag.get(`E${m[2]}`);
              if (m[1] === "P") return <span key={i} className="tag" title="unreviewed source text">source p.{pg[Number(m[2]) - 1]?.page ?? "?"}</span>;
              if (!e) return null;
              return (
                <Link key={i} href={`/issuers/${e.ticker}/`} className="tag" title={`"${e.quote}"`}
                  style={{ color: "var(--accent)", borderColor: "var(--accent)", marginLeft: 4, textDecoration: "none" }}>
                  {e.ticker} · {e.indicator_id} · FY{e.fy} · p.{e.page}
                </Link>
              );
            })}
          </p>
          {final && (
            <div style={{ fontFamily: "var(--sans)", fontSize: 12, color: "var(--ink-3)" }}>
              {final.refused ? "No qualified evidence for this question." : `${final.citations_ok} citation${final.citations_ok === 1 ? "" : "s"} verified`}
              {final.citations_bad ? ` · ${final.citations_bad} invalid citation${final.citations_bad === 1 ? "" : "s"} removed` : ""}
              {final.overridden ? " · answer replaced: no verifiable citation" : ""} · {(final.latency_ms / 1000).toFixed(1)}s
            </div>
          )}
          {ev.length > 0 && (
            <details style={{ marginTop: 16 }}>
              <summary style={{ fontFamily: "var(--sans)", fontSize: 12, color: "var(--ink-2)", cursor: "pointer" }}>Evidence handed to the model ({ev.length})</summary>
              <table className="data" style={{ marginTop: 8, fontSize: 13 }}>
                <thead><tr><th>Tag</th><th>Indicator</th><th>FY</th><th className="num">Value</th><th>Page</th><th>Quote</th></tr></thead>
                <tbody>
                  {ev.map((e) => (
                    <tr key={e.tag}>
                      <td className="mono">{e.tag}</td><td className="mono">{e.indicator_id}</td><td className="mono">{e.fy}</td>
                      <td className="num">{String(e.value)}{e.unit ? ` ${e.unit}` : ""}</td><td className="mono">{e.page}</td>
                      <td style={{ fontFamily: "var(--serif)", fontStyle: "italic", color: "var(--ink-2)" }}>{e.quote}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </details>
          )}
        </div>
      )}
    </div>
  );
}
