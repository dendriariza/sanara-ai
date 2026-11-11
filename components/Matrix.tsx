"use client";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import Link from "next/link";

export type MxInd = { id: string; label: string; group: string };
export type MxCell = { status: string; value: string; note: string };
export type MxBank = { ticker: string; name: string; state: string; countLabel: string; cells: MxCell[] };

const LABEL: Record<string, string> = {
  disclosed: "Disclosed", partial: "Partly disclosed", gap: "Confirmed gap", na: "Not applicable",
  unreviewed: "Not yet reviewed", awaiting: "Awaiting review", uncovered: "Not yet covered",
};

export default function Matrix({ inds, banks, initial }: { inds: MxInd[]; banks: MxBank[]; initial: number }) {
  const [sel, setSel] = useState(initial);
  const groups: { name: string; idx: number[] }[] = [];
  inds.forEach((ind, i) => {
    const g = groups[groups.length - 1];
    if (g && g.name === ind.group) g.idx.push(i); else groups.push({ name: ind.group, idx: [i] });
  });
  const cur = inds[sel];
  // One highlight for the selected datapoint, running down every bank's row. It glides between columns.
  const inRef = useRef<HTMLDivElement>(null);
  const [glide, setGlide] = useState<{ x: number; w: number } | null>(null);
  const useIso = typeof window === "undefined" ? useEffect : useLayoutEffect;
  useIso(() => {
    const place = () => {
      const box = inRef.current, btn = box?.querySelector<HTMLElement>(`[data-i="${sel}"]`);
      if (!box || !btn) return;
      const a = box.getBoundingClientRect(), b = btn.getBoundingClientRect();
      setGlide({ x: b.left - a.left, w: b.width });
    };
    place();
    window.addEventListener("resize", place);
    return () => window.removeEventListener("resize", place);
  }, [sel]);
  return (
    <div className="b-cols">
      <div className="main b-card" data-reveal="marks">
        <div className="mx-scroll"><div className="mx-in" ref={inRef}>
          {glide && <div className="mx-glide" aria-hidden style={{ transform: `translateX(${glide.x - 4}px)`, width: glide.w + 8 }} />}
          {banks.map((b, r) => (
            <div className="mx-row" key={b.ticker}>
              <div className="tk">{b.state === "reviewed" ? <Link href={`/issuers/${b.ticker}/`}>{b.ticker}</Link> : b.ticker}</div>
              <div className="mx-groups">
                {groups.map((g) => (
                  <div className="mx-group" key={g.name} style={{ flex: g.idx.length }}>
                    {g.idx.map((i) => (
                      <button key={i} type="button" onClick={() => setSel(i)} data-i={r === 0 ? i : undefined}
                        style={{ ["--i" as any]: i, ["--r" as any]: r }}
                        className={`mx-cell s-${b.cells[i].status}${sel === i ? " on" : ""}`}
                        aria-label={`${b.ticker}, ${inds[i].label}: ${LABEL[b.cells[i].status]}`} aria-pressed={sel === i} />
                    ))}
                  </div>
                ))}
              </div>
              <div className="ct">{b.countLabel}</div>
            </div>
          ))}
        </div></div>
        <div className="mx-legend">
          <span><i className="s-disclosed" />Disclosed</span>
          <span><i className="s-partial" />Partly disclosed</span>
          <span><i className="s-gap" />Confirmed gap</span>
          <span><i className="s-na" />Not applicable</span>
          <span><i className="s-awaiting" />Awaiting review</span>
          <span><i className="s-uncovered" />Not yet covered</span>
        </div>
      </div>
      <aside className="side mx-side" aria-live="polite" data-reveal style={{ ["--d" as any]: "120ms" }}>
        <div className="mx-fade" key={sel}>
        <div className="id">{cur?.id}</div>
        <div className="ti">{cur?.label}</div>
        <div className="gr">{cur?.group}</div>
        {banks.map((b) => {
          const c = b.cells[sel];
          const has = c.status === "disclosed" || c.status === "partial";
          return (
            <div className="ar" key={b.ticker}>
              <div className="t">{b.ticker}</div>
              <div>
                <div className={`v${has ? "" : " dim"}`}>{has && c.value ? c.value : LABEL[c.status]}</div>
                {c.note && <div className="n">{c.note}</div>}
              </div>
            </div>
          );
        })}
        </div>
      </aside>
    </div>
  );
}
