"use client";
import { useEffect, useRef, useState } from "react";
import { Link } from "next-view-transitions";

type Ev = { tag: string; obs_id: string; ticker: string; indicator_id: string; fy: number; value: any; unit: string | null; page: number; quote: string; doc_id: string; reviewed?: boolean };
type Pg = { tag: string; doc_id: string; page: number; ticker: string };
type Kn = { tag: string; slug: string; title: string };
type Turn = {
  id: number; q: string; text: string; ev: Ev[]; pg: Pg[]; kn: Kn[];
  meta: { ticker: string | null; method: string } | null; final: any; err: string; busy: boolean;
};

const EXAMPLES = [
  ["Assurance", "Did ADRO obtain external assurance for its 2025 sustainability report?"],
  ["Limbah B3", "Berapa limbah B3 yang dihasilkan ADRO pada 2025?"],
  ["Social investment", "What was ADRO's social investment in 2025?"],
  ["Tentang SANARA", "Apa itu SANARA Intelligence dan bagaimana cara kerjanya?"],
];

export default function AskClient({ staff }: { staff: boolean }) {
  const [q, setQ] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const busy = turns.some((t) => t.busy);
  const endRef = useRef<HTMLDivElement>(null);
  const taRef = useRef<HTMLTextAreaElement>(null);
  const idRef = useRef(0);

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [turns]);
  useEffect(() => { taRef.current?.focus(); }, []);

  function patch(id: number, f: (t: Turn) => Turn) { setTurns((ts) => ts.map((t) => (t.id === id ? f(t) : t))); }

  async function ask(question: string) {
    const qq = question.trim();
    if (qq.length < 3 || busy) return;
    const id = ++idRef.current;
    setTurns((ts) => [...ts, { id, q: qq, text: "", ev: [], pg: [], kn: [], meta: null, final: null, err: "", busy: true }]);
    setQ("");
    try {
      const res = await fetch("/api/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: qq }) });
      if (!res.ok || !res.body) { const j = await res.json().catch(() => ({})); patch(id, (t) => ({ ...t, err: j.error || `error ${res.status}`, busy: false })); return; }
      const reader = res.body.getReader(); const dec = new TextDecoder(); let buf = "";
      while (true) {
        const { value, done } = await reader.read(); if (done) break;
        buf += dec.decode(value, { stream: true });
        let nl;
        while ((nl = buf.indexOf("\n")) >= 0) {
          const line = buf.slice(0, nl); buf = buf.slice(nl + 1);
          if (!line.trim()) continue;
          const m = JSON.parse(line);
          if (m.type === "meta") patch(id, (t) => ({ ...t, ev: m.evidence, pg: m.pages, kn: m.knowledge ?? [], meta: { ticker: m.ticker, method: m.method } }));
          else if (m.type === "delta") patch(id, (t) => ({ ...t, text: t.text + m.text }));
          else if (m.type === "final") patch(id, (t) => ({ ...t, text: m.text, final: m }));
          else if (m.type === "error") patch(id, (t) => ({ ...t, err: m.message }));
        }
      }
    } catch (e: any) { patch(id, (t) => ({ ...t, err: e.message })); }
    patch(id, (t) => ({ ...t, busy: false }));
  }

  function onKey(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(q); }
  }

  return (
    <div className="chat">
      {turns.length === 0 ? (
        <div className="chat-empty">
          <div className="wordmark" style={{ fontSize: 22 }}>Sanara<span>.AI</span></div>
          <p className="lede" style={{ textAlign: "center", margin: "10px auto 26px", maxWidth: 52 + "ch" }}>
            Ask about any covered issuer's sustainability disclosure. Every answer cites the report page it comes from.
          </p>
          <div className="chat-examples">
            {EXAMPLES.map(([label, text]) => (
              <button key={text} type="button" className="chat-example" onClick={() => ask(text)}>
                <span className="kicker" style={{ marginBottom: 4 }}>{label}</span>
                <span>{text}</span>
              </button>
            ))}
          </div>
        </div>
      ) : (
        <div className="chat-thread">
          {turns.map((t) => <TurnView key={t.id} t={t} staff={staff} />)}
          <div ref={endRef} />
        </div>
      )}

      <div className="chat-composer">
        <form onSubmit={(e) => { e.preventDefault(); ask(q); }}>
          <textarea ref={taRef} value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={onKey} rows={1}
            placeholder="Ask about a covered issuer, or about SANARA…" disabled={busy} />
          <button type="submit" disabled={busy || q.trim().length < 3} aria-label="Ask">{busy ? "…" : "↑"}</button>
        </form>
        <div className="chat-foot">
          Sanara.AI · answers cite the report page · figures not yet reviewed are marked · each question stands alone{staff ? " · staff: unreviewed page text may be retrieved" : ""}
        </div>
      </div>
    </div>
  );
}

function TurnView({ t, staff }: { t: Turn; staff: boolean }) {
  const byTag = new Map<string, Ev>(t.ev.map((e) => [e.tag, e]));
  const parts = t.text.split(/(\[[EPK]\d+\])/g);
  return (
    <div className="turn">
      <div className="turn-q">{t.q}</div>
      <div className="turn-a">
        <div className="turn-meta">
          {t.meta ? <>Issuer {t.meta.ticker ?? "—"} · retrieval {t.meta.method} · {t.ev.length} rows{t.ev.some((e) => e.reviewed === false) ? ` (${t.ev.filter((e) => e.reviewed === false).length} not reviewed)` : ""}{t.kn.length ? ` · ${t.kn.length} SANARA notes` : ""}{staff && t.pg.length ? ` · ${t.pg.length} page excerpts` : ""}</> : "Retrieving evidence…"}
        </div>
        {t.err && <div style={{ fontFamily: "var(--sans)", fontSize: 13, color: "var(--tier-d)" }}>{t.err}</div>}
        <p className="turn-text">
          {parts.map((p, i) => {
            const m = p.match(/^\[([EPK])(\d+)\]$/);
            if (!m) return <span key={i}>{p}</span>;
            if (m[1] === "K") { const k = t.kn[Number(m[2]) - 1]; return <span key={i} className="tag chip">SANARA · {k?.title ?? "note"}</span>; }
            if (m[1] === "P") return <span key={i} className="tag chip" title="unreviewed source text">source p.{t.pg[Number(m[2]) - 1]?.page ?? "?"}</span>;
            const e = byTag.get(`E${m[2]}`);
            if (!e) return null;
            return (
              <Link key={i} href={`/issuers/${e.ticker}/`} className={`tag chip chip-ev${e.reviewed === false ? " chip-unrev" : ""}`} title={`"${e.quote}"`}>
                {e.ticker} · {e.indicator_id} · FY{e.fy} · {e.page ? `p.${e.page}` : "not found"}{e.reviewed === false ? " · not reviewed" : ""}
              </Link>
            );
          })}
          {t.busy && <span className="cursor" />}
        </p>
        {t.final && (
          <div className="turn-meta">
            {t.final.refused ? "No evidence for this question" : `${t.final.citations_ok} citation${t.final.citations_ok === 1 ? "" : "s"} verified`}
            {t.final.citations_bad ? ` · ${t.final.citations_bad} invalid removed` : ""}
            {t.final.overridden ? " · answer replaced: no verifiable citation" : ""} · {(t.final.latency_ms / 1000).toFixed(1)}s
          </div>
        )}
        {t.ev.length > 0 && (
          <details className="turn-ev">
            <summary>Evidence handed to the model ({t.ev.length})</summary>
            <table className="data" style={{ marginTop: 8, fontSize: 13 }}>
              <thead><tr><th>Tag</th><th>Indicator</th><th>FY</th><th className="num">Value</th><th>Page</th><th>Quote</th></tr></thead>
              <tbody>
                {t.ev.map((e) => (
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
    </div>
  );
}
