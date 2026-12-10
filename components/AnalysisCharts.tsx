import type { ReactNode } from "react";

/** Charts for the Analysis pages. Server-rendered SVG, no client script: the figures are few and fixed, and the page must read
 *  the same with scripts off. Each chart is drawn the same way for every lens; a lens only chooses which series keep their colour,
 *  which numbered marks are drawn on it, and the sentence under the title. All numbers and mark texts come from lib/gpf/analysis.json. */

export type Pin = { n: number; x: string; series: string | null; text: string };
export type Lens = { emph?: string[]; pins?: Pin[]; reading?: string };
export type Series = { key: string; label: string; slot: number; values: (number | null)[] };
export type Chart = {
  id: string; title: string; kind: string; unit: string; x: string[]; series: Series[]; method: string; caveat?: string | null;
  sources: { label: string; url: string | null }[]; badge?: string; figUnit?: string; lenses: Record<string, Lens>;
  stats?: { label: string; value: string; note: string }[]; totalOf?: string[];
  rows?: { id: string; name: string; answer: string; quote: string | null; ref: string | null }[];
  arith?: { name: string; year: number; result: string; detail: string }[];
  conflicts?: { name: string; year: number; detail: string }[];
  restated?: { name: string; year: number; detail: string }[];
  notes?: { text: string; ref: string; url: string }[];
};

// Categorical slots in fixed order (validated for adjacent pairs on a light surface). A series keeps its slot on every chart.
const SLOT = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"];
const MUTE = "#d3d9d2", INK = "#0f2a2c", INK2 = "#35524f", INK3 = "#5d736e", GRID = "#e6eae4", SURFACE = "#ffffff";
const W = 560;      // close to the card's content width, so 12px text renders near 12px
const col = (s: Series, lens: Lens) => (lens.emph === undefined || lens.emph.includes(s.key) ? SLOT[(s.slot - 1) % SLOT.length] : MUTE);
const on = (s: Series, lens: Lens) => lens.emph === undefined || lens.emph.includes(s.key);
const fmt = (v: number) => (Math.abs(v) >= 100 ? v.toLocaleString("en-US", { maximumFractionDigits: 0 }) : Math.abs(v) >= 10 ? v.toLocaleString("en-US", { maximumFractionDigits: 1 }) : v.toLocaleString("en-US", { maximumFractionDigits: 2 }));

function ticks(lo: number, hi: number, n = 4): number[] {
  const span = hi - lo || 1, raw = span / n, mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
  const start = Math.floor(lo / step) * step, out: number[] = [];
  for (let v = start; v <= hi + step * 0.999; v += step) out.push(Math.round(v * 1e6) / 1e6);
  return out;
}

function PinMark({ x, y, n }: { x: number; y: number; n: number }) {
  return (
    <g>
      <circle cx={x} cy={y} r={11} fill={SURFACE} />
      <circle cx={x} cy={y} r={9} fill={INK} />
      <text className="pn" x={x} y={y + 4} textAnchor="middle" fontSize={11} fontWeight={600} fill="#e4e97a">{n}</text>
    </g>
  );
}

function Axis({ t, y, x0, x1, unitFmt }: { t: number[]; y: (v: number) => number; x0: number; x1: number; unitFmt?: (v: number) => string }) {
  return (
    <g>
      {t.map((v) => (
        <g key={v}>
          <line x1={x0} x2={x1} y1={y(v)} y2={y(v)} stroke={GRID} strokeWidth={1} />
          <text className="tk" x={x0 - 8} y={y(v) + 4} textAnchor="end" fontSize={12} fill={INK3}>{unitFmt ? unitFmt(v) : fmt(v)}</text>
        </g>
      ))}
    </g>
  );
}

function Legend({ c, lens }: { c: Chart; lens: Lens }) {
  if (c.series.length < 2) return null;
  return (
    <ul className="an-legend">
      {c.series.map((s) => <li key={s.key} className={on(s, lens) ? undefined : "off"}><i style={{ background: col(s, lens) }} />{s.label}</li>)}
    </ul>
  );
}

/* ------------------------------------------------------------------ line */
function LineChart({ c, lens, h = 300, small = false }: { c: Chart; lens: Lens; h?: number; small?: boolean }) {
  const L = small ? 38 : 44, R = small ? 50 : 58, T = 22, B = 30, w = small ? 270 : W;
  const vals = c.series.flatMap((s) => s.values.filter((v): v is number => v !== null));
  const mn = Math.min(...vals), mx = Math.max(...vals);
  const zero = mn / mx < 0.6 || mn <= 0;                       // a baseline of zero unless the series sit in a narrow band well above it
  const t = ticks(zero ? 0 : mn - (mx - mn) * 0.15, mx, small ? 3 : 4), lo = t[0], hi = t[t.length - 1];
  const X = (i: number) => L + (c.x.length === 1 ? 0 : (i * (w - L - R)) / (c.x.length - 1));
  const Yv = (v: number) => T + (1 - (v - lo) / (hi - lo)) * (h - T - B);
  // end labels: one per series, pushed apart so they never overlap
  const ends = c.series.map((s) => { let i = s.values.length - 1; while (i >= 0 && s.values[i] === null) i--; return { s, i, y: i >= 0 ? Yv(s.values[i] as number) : 0 }; }).filter((e) => e.i >= 0).sort((a, b) => a.y - b.y);
  for (let k = 1; k < ends.length; k++) if (ends[k].y - ends[k - 1].y < 15) ends[k].y = ends[k - 1].y + 15;
  const order = [...c.series].sort((a, b) => Number(on(a, lens)) - Number(on(b, lens)));
  return (
    <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label={`${c.title}. ${lens.reading ?? ""}`} className="an-svg">
      <Axis t={t} y={Yv} x0={L} x1={w - R} />
      {c.x.map((lab, i) => <text key={lab} x={X(i)} y={h - 8} textAnchor="middle" fontSize={12} fill={INK3}>{small && c.x.length > 4 ? (i % 2 === c.x.length % 2 ? "" : lab) : lab}</text>)}
      {order.map((s) => {
        const pts = s.values.map((v, i) => (v === null ? null : [X(i), Yv(v)] as const));
        const d = pts.reduce((acc, p, i) => (p ? acc + `${i === 0 || !pts[i - 1] ? "M" : "L"}${p[0].toFixed(1)},${p[1].toFixed(1)} ` : acc), "");
        return (
          <g key={s.key}>
            <path d={d} fill="none" stroke={col(s, lens)} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
            {pts.map((p, i) => p && (
              <circle key={i} cx={p[0]} cy={p[1]} r={small ? 3 : 4} fill={col(s, lens)} stroke={SURFACE} strokeWidth={2}>
                <title>{`${c.x[i]} · ${s.label}: ${fmt(s.values[i] as number)} ${c.unit}`}</title>
              </circle>
            ))}
          </g>
        );
      })}
      {ends.map(({ s, i, y }) => (
        <text key={s.key} x={X(i) + 11} y={y + 4} fontSize={12.5} fill={on(s, lens) ? INK : INK3}>{fmt(s.values[i] as number)}</text>
      ))}
      {(() => {
        // marks sit above-left of their point; two marks on the same year are pushed apart so neither hides the other
        const ps = (lens.pins ?? []).map((p) => {
          const i = c.x.indexOf(p.x), s = c.series.find((q) => q.key === p.series), v = s ? s.values[i] : null;
          return { p, i, y: v === null || v === undefined ? T - 6 : Yv(v) - 17 };
        }).filter((q) => q.i >= 0).sort((a, b) => b.y - a.y);
        for (let k = 1; k < ps.length; k++) if (ps[k].i === ps[k - 1].i && ps[k - 1].y - ps[k].y < 22) ps[k].y = ps[k - 1].y - 22;
        return ps.map(({ p, i, y }) => <PinMark key={p.n} n={p.n} x={X(i) - 13} y={Math.max(y, 11)} />);
      })()}
    </svg>
  );
}

/* ------------------------------------------------------------------ stacked columns (absolute, or shares of 100) */
function StackChart({ c, lens, share = false }: { c: Chart; lens: Lens; share?: boolean }) {
  const L = 44, R = 30, T = 34, B = 30, h = 320, bw = 24;
  const totals = c.x.map((_, i) => c.series.reduce((a, s) => a + (s.values[i] ?? 0), 0));
  const t = share ? [0, 25, 50, 75, 100] : ticks(0, Math.max(...totals)), hi = t[t.length - 1];
  const band = (W - L - R) / c.x.length, X = (i: number) => L + band * (i + 0.5);
  const Yv = (v: number) => T + (1 - v / hi) * (h - T - B);
  return (
    <svg viewBox={`0 0 ${W} ${h}`} role="img" aria-label={`${c.title}. ${lens.reading ?? ""}`} className="an-svg">
      <Axis t={t} y={Yv} x0={L} x1={W - R} unitFmt={share ? (v) => `${v}%` : undefined} />
      {c.x.map((lab, i) => {
        let acc = 0; const segs: ReactNode[] = [];
        const live = c.series.filter((s) => (s.values[i] ?? 0) > 0);
        live.forEach((s, k) => {
          const v = s.values[i] as number, y1 = Yv(acc + v), y0 = Yv(acc), top = k === live.length - 1;
          const hh = Math.max(y0 - y1 - 2, 1);                 // a 2px gap in the surface colour separates the segments
          segs.push(top
            ? <path key={s.key} d={`M${X(i) - bw / 2},${y1 + hh} v${-(hh - 4)} q0,-4 4,-4 h${bw - 8} q4,0 4,4 v${hh - 4} z`} fill={col(s, lens)}><title>{`${lab} · ${s.label}: ${fmt(v)} ${share ? "%" : c.unit}`}</title></path>
            : <rect key={s.key} x={X(i) - bw / 2} y={y1} width={bw} height={hh} fill={col(s, lens)}><title>{`${lab} · ${s.label}: ${fmt(v)} ${share ? "%" : c.unit}`}</title></rect>);
          acc += v;
        });
        return (
          <g key={lab}>
            {segs}
            {!share && !c.totalOf && <text x={X(i)} y={Yv(totals[i]) - 8} textAnchor="middle" fontSize={12.5} fill={INK}>{fmt(totals[i])}</text>}
            {!share && c.totalOf && (() => {
              // label only the series that make one total (employees), and show the rest (contractors) as their own "+n"
              const inT = c.series.filter((s) => c.totalOf!.includes(s.key)), rest = c.series.filter((s) => !c.totalOf!.includes(s.key));
              const sub = inT.reduce((a, s) => a + (s.values[i] ?? 0), 0), extra = rest.reduce((a, s) => a + (s.values[i] ?? 0), 0);
              return <>
                {sub > 0 && <text x={X(i) + (extra > 0 ? bw / 2 + 6 : 0)} y={extra > 0 ? Yv(sub) + 4 : Yv(sub) - 8} textAnchor={extra > 0 ? "start" : "middle"} fontSize={12.5} fill={INK}>{fmt(sub)}</text>}
                {extra > 0 && <text x={X(i)} y={Yv(totals[i]) - 8} textAnchor="middle" fontSize={12} fill={INK3}>{`+${fmt(extra)}`}</text>}
              </>;
            })()}
            <text x={X(i)} y={h - 8} textAnchor="middle" fontSize={12} fill={INK3}>{lab}</text>
          </g>
        );
      })}
      {(lens.pins ?? []).map((p, k) => {
        const i = c.x.indexOf(p.x); if (i < 0) return null;
        const sIdx = c.series.findIndex((q) => q.key === p.series);
        if (sIdx < 0) return <PinMark key={p.n} n={p.n} x={X(i) + (share ? 0 : 30) + k * 0} y={share ? T - 16 : Yv(totals[i]) - 12} />;
        const below = c.series.slice(0, sIdx).reduce((a, s) => a + (s.values[i] ?? 0), 0), v = c.series[sIdx].values[i] ?? 0;
        return <PinMark key={p.n} n={p.n} x={X(i) + bw / 2 + 16} y={Yv(below + v / 2)} />;
      })}
    </svg>
  );
}

/* ------------------------------------------------------------------ grouped columns */
function BarChart({ c, lens }: { c: Chart; lens: Lens }) {
  const L = 44, R = 20, T = 40, B = 30, h = 300, bw = 24, gap = c.series.length > 1 ? 8 : 2;      // grouped columns sit apart so their value labels do not touch
  const vals = c.series.flatMap((s) => s.values.filter((v): v is number => v !== null));
  const t = ticks(0, Math.max(...vals)), hi = t[t.length - 1];
  const band = (W - L - R) / c.x.length, X = (i: number) => L + band * (i + 0.5);
  const Yv = (v: number) => T + (1 - v / hi) * (h - T - B);
  const gw = c.series.length * bw + (c.series.length - 1) * gap;
  return (
    <svg viewBox={`0 0 ${W} ${h}`} role="img" aria-label={`${c.title}. ${lens.reading ?? ""}`} className="an-svg">
      <Axis t={t} y={Yv} x0={L} x1={W - R} />
      {c.x.map((lab, i) => (
        <g key={lab}>
          {c.series.map((s, k) => {
            const v = s.values[i]; if (v === null) return null;
            const x = X(i) - gw / 2 + k * (bw + gap), y = Yv(v), hh = Math.max(h - B - y, 1);
            return (
              <g key={s.key}>
                <path d={`M${x},${y + hh} v${-(hh - 4)} q0,-4 4,-4 h${bw - 8} q4,0 4,4 v${hh - 4} z`} fill={col(s, lens)}><title>{`${lab} · ${s.label}: ${fmt(v)} ${c.unit}`}</title></path>
                {(i === c.x.length - 1 || c.series.length === 1) && on(s, lens) && <text x={x + bw / 2} y={y - 7} textAnchor="middle" fontSize={12} fill={INK}>{fmt(v)}</text>}
              </g>
            );
          })}
          <text x={X(i)} y={h - 8} textAnchor="middle" fontSize={12} fill={INK3}>{lab}</text>
        </g>
      ))}
      {(lens.pins ?? []).map((p) => {
        const i = c.x.indexOf(p.x), k = c.series.findIndex((q) => q.key === p.series); if (i < 0) return null;
        if (k < 0) return <PinMark key={p.n} n={p.n} x={X(i) - gw / 2 - 18} y={T - 14} />;
        const v = c.series[k].values[i] ?? 0;
        return <PinMark key={p.n} n={p.n} x={X(i) - gw / 2 + k * (bw + gap) + bw / 2} y={Yv(v) - 30} />;   // above the value label
      })}
    </svg>
  );
}

/* ------------------------------------------------------------------ horizontal bars (long category names) */
function HBarChart({ c, lens }: { c: Chart; lens: Lens }) {
  // drawn in HTML, not SVG, so long instrument names wrap and the rows stack on a phone
  const s = c.series[0];
  const hi = Math.max(...s.values.filter((v): v is number => v !== null));
  return (
    <div className="an-hb" role="img" aria-label={`${c.title}. ${lens.reading ?? ""}`}>
      {c.x.map((lab, i) => {
        const v = s.values[i]; if (v === null) return null;
        const pin = (lens.pins ?? []).find((p) => p.x === lab);
        return (
          <div key={lab} className="an-hb-row">
            <span className="l">{lab}</span>
            <span className="b">
              <i style={{ width: `calc((100% - 92px) * ${(v / hi).toFixed(4)})`, background: col(s, lens) }} title={`${lab}: ${fmt(v)} ${c.unit}`} />
              <em>{fmt(v)}{c.unit.startsWith("Times") ? "×" : ""}</em>
              {pin && <b className="an-pin">{pin.n}</b>}
            </span>
          </div>
        );
      })}
    </div>
  );
}

/* ------------------------------------------------------------------ the chart card */
/** Other angles on the same chart: the reading and points each further lens draws attention to (marks are drawn for the first only). */
export type OtherLens = { name: string; reading?: string; pins?: Pin[] };

export function ChartCard({ c, lensKey, others = [] }: { c: Chart; lensKey: string; others?: OtherLens[] }) {
  const lens = c.lenses[lensKey] ?? {};
  const pins = lens.pins ?? [];
  return (
    <section className={`b-card an-card${["checks", "table", "multi"].includes(c.kind) ? " an-wide" : ""}`} id={c.id}>
      <header>
        <div className="an-k"><span>{c.unit || "As printed"}</span><em>{c.badge ?? "Not reviewed"}</em></div>
        <h3>{c.title}</h3>
        {lens.reading && <p className="an-reading">{lens.reading}</p>}
      </header>
      {["line", "stack", "share", "bars"].includes(c.kind) && <Legend c={c} lens={lens} />}
      {c.kind === "line" && <div className="an-plot"><LineChart c={c} lens={lens} /></div>}
      {c.kind === "stack" && <div className="an-plot"><StackChart c={c} lens={lens} /></div>}
      {c.kind === "share" && <div className="an-plot"><StackChart c={c} lens={lens} share /></div>}
      {c.kind === "bars" && <div className="an-plot"><BarChart c={c} lens={lens} /></div>}
      {c.kind === "hbars" && <HBarChart c={c} lens={lens} />}
      {c.kind === "multi" && (
        <>
          <div className="an-multi">
            {c.series.map((s) => (
              <figure key={s.key}>
                <figcaption>{s.label}, %</figcaption>
                <LineChart c={{ ...c, series: [s] }} lens={{}} h={170} small />
              </figure>
            ))}
          </div>
          {c.stats && <dl className="an-stats">{c.stats.map((s) => <div key={s.label}><dt>{s.label}</dt><dd>{s.value}</dd><p>{s.note}</p></div>)}</dl>}
        </>
      )}
      {c.kind === "ladder" && (
        <div className="an-scroll"><table className="an-ladder">
          <thead><tr><th />{c.x.map((y) => <th key={y}>{y}{pins.filter((p) => p.x === y).map((p) => <b key={p.n} className="an-pin">{p.n}</b>)}</th>)}</tr></thead>
          <tbody>{c.series.map((s) => <tr key={s.key}><td>{s.label}</td>{s.values.map((v, i) => <td key={i}>{v ? <i title={`${s.label}: a series matures in ${c.x[i]}`} /> : null}</td>)}</tr>)}</tbody>
        </table></div>
      )}
      {c.kind === "table" && c.rows && (
        <div className="an-rows">
          {c.rows.map((r) => (
            <div key={r.id} className={r.quote ? undefined : "none"}>
              <h4>{r.name}</h4>
              <p className="a">{r.answer === "Y" ? "Yes" : r.answer === "N" ? "No" : r.answer}</p>
              {r.quote && <blockquote>“{r.quote}”<cite>{r.ref}</cite></blockquote>}
            </div>
          ))}
        </div>
      )}
      {c.kind === "checks" && (
        <div className="an-checks">
          <h4>Arithmetic</h4>
          <div className="an-scroll"><table>
            <thead><tr><th>Check</th><th>Year</th><th>Result</th><th>Figures, {c.figUnit ?? "IDR billion"}</th></tr></thead>
            <tbody>{(c.arith ?? []).map((a, k) => <tr key={k}><td>{a.name}</td><td>{a.year}</td><td><span className={a.result === "Ties" || a.result === "Matches" ? "ok" : "no"}>{a.result}</span></td><td>{a.detail}</td></tr>)}</tbody>
          </table></div>
          <h4>Printed two ways in the same report</h4>
          <div className="an-scroll"><table><tbody>{(c.conflicts ?? []).map((a, k) => <tr key={k}><td>{a.name}</td><td>{a.year}</td><td>{a.detail}</td></tr>)}</tbody></table></div>
          <h4>Restated in a later report</h4>
          <div className="an-scroll"><table><tbody>{(c.restated ?? []).map((a, k) => <tr key={k}><td>{a.name}</td><td>{a.year}</td><td>{a.detail}</td></tr>)}</tbody></table></div>
          {(c.notes ?? []).map((n, k) => <p key={k} className="an-note">{n.text} <a href={n.url} target="_blank" rel="noopener noreferrer">{n.ref}</a></p>)}
        </div>
      )}
      {pins.length > 0 && c.kind !== "ladder" && (
        <ol className="an-pins">{pins.map((p) => <li key={p.n}><b className="an-pin">{p.n}</b>{p.text}</li>)}</ol>
      )}
      {pins.length > 0 && c.kind === "ladder" && <ol className="an-pins">{pins.map((p) => <li key={p.n}><b className="an-pin">{p.n}</b>{p.text}</li>)}</ol>}
      {c.caveat && <p className="an-caveat">{c.caveat}</p>}
      {others.length > 0 && (
        <div className="an-others">
          {others.map((o) => (
            <div key={o.name}>
              <h4>{o.name}</h4>
              {o.reading && <p>{o.reading}</p>}
              {(o.pins ?? []).length > 0 && <ul>{o.pins!.map((p) => <li key={p.n}>{p.text}</li>)}</ul>}
            </div>
          ))}
        </div>
      )}
      <footer>
        {c.series.length > 0 && !["ladder"].includes(c.kind) && (
          <details>
            <summary>Figures</summary>
            <div className="an-scroll"><table className="an-data">
              <thead><tr><th>{c.unit}</th>{c.x.map((x) => <th key={x}>{x}</th>)}</tr></thead>
              <tbody>{c.series.map((s) => <tr key={s.key}><td>{s.label}</td>{s.values.map((v, i) => <td key={i}>{v === null ? "" : fmt(v)}</td>)}</tr>)}</tbody>
            </table></div>
          </details>
        )}
        <details>
          <summary>How this is calculated</summary>
          <p>{c.method}</p>
        </details>
        {c.sources.length > 0 && (
          <p className="an-src">Sources: {c.sources.map((s, i) => <span key={i}>{i > 0 && "; "}{s.url ? <a href={s.url} target="_blank" rel="noopener noreferrer">{s.label}</a> : s.label}</span>)}</p>
        )}
      </footer>
    </section>
  );
}
