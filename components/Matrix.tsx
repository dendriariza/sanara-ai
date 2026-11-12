"use client";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link } from "next-view-transitions";

export type MxInd = { id: string; label: string; group: string };
export type MxCell = { status: string; value: string; note: string };
export type MxBank = { ticker: string; name: string; state: string; countLabel: string; cells: MxCell[] };

const LABEL: Record<string, string> = {
  disclosed: "Disclosed", partial: "Partly disclosed", gap: "Confirmed gap", na: "Not applicable",
  machine: "Not reviewed", machine_gap: "Not found, not reviewed",
  unreviewed: "Not reviewed", awaiting: "In progress", uncovered: "Not covered",
};
const FILTERS = [["all", "All"], ["disclosed", "Disclosed"], ["gap", "Gaps only"]] as const;
type Filter = (typeof FILTERS)[number][0];
const has = (c: MxCell) => c.status === "disclosed" || c.status === "partial" || c.status === "machine";
const useIso = typeof window === "undefined" ? useEffect : useLayoutEffect;

function Legend() {
  return (
    <div className="mx-legend">
      <span><i className="s-disclosed" />Disclosed</span>
      <span><i className="s-partial" />Partly disclosed</span>
      <span><i className="s-gap" />Confirmed gap</span>
      <span><i className="s-na" />Not applicable</span>
      <span><i className="s-machine" />Not reviewed</span>
      <span><i className="s-machine_gap" />Not found, not reviewed</span>
      <span><i className="s-uncovered" />Not covered</span>
    </div>
  );
}

export default function Matrix({ inds, banks, initial }: { inds: MxInd[]; banks: MxBank[]; initial: number }) {
  const [sel, setSel] = useState(initial);
  const [filter, setFilter] = useState<Filter>("all");
  const [theme, setTheme] = useState("");
  const [mb, setMb] = useState(0);          // phone: which bank is showing
  const [sheet, setSheet] = useState(false); // phone: detail sheet
  const [tip, setTip] = useState<{ x: number; y: number; b: number; i: number } | null>(null);

  const groups: { name: string; code: string; idx: number[] }[] = [];
  inds.forEach((ind, i) => {
    const g = groups[groups.length - 1];
    if (g && g.name === ind.group) g.idx.push(i);
    else groups.push({ name: ind.group, code: ind.id.replace(/[^A-Za-z].*$/, "") || ind.id.slice(0, 1), idx: [i] });
  });
  const cur = inds[sel];
  const dim = (c: MxCell, i: number) =>
    (theme !== "" && inds[i].group !== theme) || (filter === "disclosed" && !has(c)) || (filter === "gap" && c.status !== "gap" && c.status !== "machine_gap");

  // One highlight for the selected datapoint, running down every bank's row. It glides between columns.
  const cardRef = useRef<HTMLDivElement>(null);
  const inRef = useRef<HTMLDivElement>(null);
  const [glide, setGlide] = useState<{ x: number; w: number } | null>(null);
  useIso(() => {
    const place = () => {
      const box = inRef.current, btn = box?.querySelector<HTMLElement>(`[data-i="${sel}"]`);
      if (!box || !btn || !btn.offsetWidth) return;
      const a = box.getBoundingClientRect(), b = btn.getBoundingClientRect();
      setGlide({ x: b.left - a.left, w: b.width });
    };
    place();
    window.addEventListener("resize", place);
    return () => window.removeEventListener("resize", place);
  }, [sel]);

  useEffect(() => {
    document.documentElement.classList.toggle("sheet-open", sheet);
    return () => document.documentElement.classList.remove("sheet-open");
  }, [sheet]);

  const showTip = (e: React.MouseEvent<HTMLElement>, b: number, i: number) => {
    const card = cardRef.current; if (!card) return;
    const a = card.getBoundingClientRect(), r = e.currentTarget.getBoundingClientRect();
    setTip({ x: Math.min(Math.max(r.left + r.width / 2 - a.left, 130), a.width - 130), y: r.top - a.top, b, i });
  };
  const touch = useRef(0);
  const swipe = (dx: number) => { if (Math.abs(dx) > 60) setMb((k) => Math.min(banks.length - 1, Math.max(0, k + (dx < 0 ? 1 : -1)))); };
  const bank = banks[mb] ?? banks[0];

  return (
    <div>
      <div className="mx-filters" data-reveal>
        <div className="seg" role="group" aria-label="Show">
          {FILTERS.map(([k, l]) => (
            <button key={k} type="button" className={filter === k ? "on" : ""} aria-pressed={filter === k} onClick={() => setFilter(k)}>{l}</button>
          ))}
        </div>
        <label className="pick">
          <span>Theme</span>
          <select value={theme} onChange={(e) => setTheme(e.target.value)}>
            <option value="">All themes</option>
            {groups.map((g) => <option key={g.name} value={g.name}>{g.name}</option>)}
          </select>
        </label>
      </div>

      {/* Wide screens: every bank at once */}
      <div className="b-cols mx-desk">
        <div className="main b-card" data-reveal="marks" ref={cardRef} style={{ position: "relative" }}>
          <div className="mx-scroll"><div className="mx-in" ref={inRef} onMouseLeave={() => setTip(null)}>
            {glide && <div className="mx-glide" aria-hidden style={{ transform: `translateX(${glide.x - 4}px)`, width: glide.w + 8 }} />}
            <div className="mx-row head" aria-hidden>
              <div className="tk" />
              <div className="mx-groups">
                {groups.map((g) => (
                  <div key={g.name} className={`mx-group lab${g.name === cur?.group ? " on" : ""}${theme && theme !== g.name ? " off" : ""}`} style={{ flex: g.idx.length }} title={g.name}>
                    <span>{g.idx.length >= 6 ? g.name : g.code}</span>
                  </div>
                ))}
              </div>
              <div className="ct" />
            </div>
            {banks.map((b, r) => (
              <div className="mx-row" key={b.ticker}>
                <div className="tk">{b.state !== "uncovered" ? <Link href={`/issuers/${b.ticker}/`}>{b.ticker}</Link> : b.ticker}</div>
                <div className="mx-groups">
                  {groups.map((g) => (
                    <div className="mx-group" key={g.name} style={{ flex: g.idx.length }}>
                      {g.idx.map((i) => (
                        <button key={i} type="button" onClick={() => setSel(i)} data-i={r === 0 ? i : undefined}
                          onMouseEnter={(e) => showTip(e, r, i)} onFocus={() => setSel(i)}
                          style={{ ["--i" as any]: i, ["--r" as any]: r }}
                          className={`mx-cell s-${b.cells[i].status}${sel === i ? " on" : ""}${dim(b.cells[i], i) ? " dim" : ""}`}
                          aria-label={`${b.ticker}, ${inds[i].label}: ${LABEL[b.cells[i].status]}`} aria-pressed={sel === i} />
                      ))}
                    </div>
                  ))}
                </div>
                <div className="ct">{b.countLabel}</div>
              </div>
            ))}
          </div></div>
          {tip && (
            <div className="mx-tip" style={{ left: tip.x, top: tip.y }} aria-hidden>
              <div className="a"><b>{inds[tip.i].id}</b> {inds[tip.i].label}</div>
              <div className="b"><span>{banks[tip.b].ticker}</span>{has(banks[tip.b].cells[tip.i]) && banks[tip.b].cells[tip.i].value ? banks[tip.b].cells[tip.i].value : LABEL[banks[tip.b].cells[tip.i].status]}</div>
            </div>
          )}
          <Legend />
        </div>
        <aside className="side mx-side" aria-live="polite" data-reveal style={{ ["--d" as any]: "120ms" }}>
          <div className="mx-fade" key={sel}>
            <div className="id">{cur?.id}</div>
            <div className="ti">{cur?.label}</div>
            <div className="gr">{cur?.group}</div>
            {banks.map((b) => {
              const c = b.cells[sel];
              return (
                <div className="ar" key={b.ticker}>
                  <div className="t">{b.ticker}</div>
                  <div>
                    <div className={`v${has(c) ? "" : " dim"}`}>{has(c) && c.value ? c.value : LABEL[c.status]}</div>
                    {c.note && <div className="n">{c.note}</div>}
                  </div>
                </div>
              );
            })}
          </div>
        </aside>
      </div>

      {/* Phones: one bank at a time */}
      <div className="mx-m">
        <div className="mx-tabs" role="tablist" aria-label="Company">
          {banks.map((b, k) => (
            <button key={b.ticker} type="button" role="tab" aria-selected={k === mb} className={k === mb ? "on" : ""} onClick={() => setMb(k)}>
              {b.ticker}<small>{b.countLabel}</small>
            </button>
          ))}
        </div>
        <div className="b-card mx-mcard" onTouchStart={(e) => { touch.current = e.touches[0].clientX; }}
          onTouchEnd={(e) => swipe(e.changedTouches[0].clientX - touch.current)}>
          <div className="mx-mbody" key={mb}>
            <div className="mx-mhead">
              <div className="nm">{bank.name}</div>
              {bank.state !== "uncovered" && <Link href={`/issuers/${bank.ticker}/`}>Open →</Link>}
            </div>
            {groups.map((g) => (
              <div className={`mx-mg${theme && theme !== g.name ? " off" : ""}`} key={g.name}>
                <div className="lab">{g.name}</div>
                <div className="grid">
                  {g.idx.map((i) => (
                    <button key={i} type="button" onClick={() => { setSel(i); setSheet(true); }}
                      className={`mx-cell s-${bank.cells[i].status}${dim(bank.cells[i], i) ? " dim" : ""}`}
                      aria-label={`${inds[i].label}: ${LABEL[bank.cells[i].status]}`} />
                  ))}
                </div>
              </div>
            ))}
          </div>
          <Legend />
          <div className="mx-hint">Tap a mark for detail. Swipe to change company.</div>
        </div>
        <div className={`mx-sheet${sheet ? " open" : ""}`} aria-hidden={!sheet}>
          <button type="button" className="bg" aria-label="Close" tabIndex={-1} onClick={() => setSheet(false)} />
          <div className="panel" role="dialog" aria-label={cur?.label}>
            <button type="button" className="grab" aria-label="Close" onClick={() => setSheet(false)}><i /></button>
            <div className="id">{cur?.id} · {cur?.group}</div>
            <div className="ti">{cur?.label}</div>
            {banks.map((b, k) => {
              const c = b.cells[sel];
              return (
                <div className={`ar${k === mb ? " me" : ""}`} key={b.ticker}>
                  <div className="t">{b.ticker}</div>
                  <div>
                    <div className={`v${has(c) ? "" : " dim"}`}>{has(c) && c.value ? c.value : LABEL[c.status]}</div>
                    {c.note && <div className="n">{c.note}</div>}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
