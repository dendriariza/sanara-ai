"use client";
import { useState } from "react";

/** Before/after slider: the earlier picture on the left of the handle, the later on the right. */
export function BeforeAfter({ before, after, a, b, alt }: { before: string; after: string; a: string; b: string; alt: string }) {
  const [x, setX] = useState(50);
  return (
    <div className="sat-ba">
      <img src={after} alt={`${alt}, ${b}`} />
      <img src={before} alt={`${alt}, ${a}`} style={{ clipPath: `inset(0 ${100 - x}% 0 0)` }} />
      <div className="sat-ba-line" style={{ left: `${x}%` }} />
      <span className="sat-ba-tag" style={{ left: 8 }}>{a}</span>
      <span className="sat-ba-tag" style={{ right: 8 }}>{b}</span>
      <input type="range" min={0} max={100} value={x} onChange={(e) => setX(+e.target.value)} aria-label={`Slide between ${a} and ${b}`} />
    </div>
  );
}

/** Year picker over the yearly true-colour pictures. */
export function YearStrip({ site, years, alt }: { site: string; years: number[]; alt: string }) {
  const [y, setY] = useState(years[years.length - 1]);
  return (
    <div>
      <img className="sat-img" src={`/satellite/${site}_${y}.png`} alt={`${alt}, dry season ${y}`} />
      <div className="sat-years">{years.map((v) => <button key={v} className={v === y ? "on" : ""} onClick={() => setY(v)}>{v}</button>)}</div>
    </div>
  );
}
