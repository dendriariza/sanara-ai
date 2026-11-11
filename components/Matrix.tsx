"use client";
import { useState } from "react";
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
  return (
    <div className="b-cols">
      <div className="main b-card">
        <div className="mx-scroll"><div className="mx-in">
          {banks.map((b) => (
            <div className="mx-row" key={b.ticker}>
              <div className="tk">{b.state === "reviewed" ? <Link href={`/issuers/${b.ticker}/`}>{b.ticker}</Link> : b.ticker}</div>
              <div className="mx-groups">
                {groups.map((g) => (
                  <div className="mx-group" key={g.name} style={{ flex: g.idx.length }}>
                    {g.idx.map((i) => (
                      <button key={i} type="button" onClick={() => setSel(i)}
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
      <aside className="side mx-side" aria-live="polite">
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
      </aside>
    </div>
  );
}
