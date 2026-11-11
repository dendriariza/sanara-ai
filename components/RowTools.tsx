"use client";
import { useEffect, useState } from "react";

/** Search box over the server-rendered datapoint rows (.ev[data-q] inside .ev-group). */
export function RowSearch({ placeholder = "Search the datapoints" }: { placeholder?: string }) {
  const [q, setQ] = useState("");
  const [n, setN] = useState<number | null>(null);
  useEffect(() => {
    const t = q.trim().toLowerCase();
    let shown = 0;
    document.querySelectorAll<HTMLElement>(".ev-group").forEach((g) => {
      let any = false;
      g.querySelectorAll<HTMLElement>(".ev[data-q]").forEach((r) => {
        const ok = !t || (r.dataset.q ?? "").includes(t);
        r.hidden = !ok;
        if (ok) { any = true; shown++; }
      });
      g.hidden = !any;
      if (t && any) g.classList.add("shown");
    });
    setN(t ? shown : null);
  }, [q]);
  return (
    <div className="row-search">
      <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden><circle cx="9" cy="9" r="6" fill="none" stroke="currentColor" strokeWidth="1.6" /><path d="M13.5 13.5 18 18" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></svg>
      <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={placeholder} aria-label={placeholder} />
      {n != null && <span className="cnt">{n === 0 ? "No match" : `${n} found`}</span>}
    </div>
  );
}

/** Theme index that follows the scroll position. */
export function GroupIndex({ groups }: { groups: { id: string; name: string; count: string }[] }) {
  const [cur, setCur] = useState(groups[0]?.id);
  useEffect(() => {
    if (!("IntersectionObserver" in window)) return;
    const io = new IntersectionObserver((es) => {
      const vis = es.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
      if (vis[0]) setCur(vis[0].target.id);
    }, { rootMargin: "-18% 0px -62% 0px" });
    groups.forEach((g) => { const el = document.getElementById(g.id); if (el) io.observe(el); });
    return () => io.disconnect();
  }, [groups]);
  return (
    <nav className="g-index" aria-label="Themes">
      {groups.map((g) => (
        <a key={g.id} href={`#${g.id}`} className={cur === g.id ? "on" : ""}><span>{g.name}</span><em>{g.count}</em></a>
      ))}
    </nav>
  );
}
