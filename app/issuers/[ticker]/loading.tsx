import { TopBar } from "@/components/Chrome";

/** Shown while a page is being fetched: the page's shape, not a blank screen. */
export default function Loading() {
  return (
    <>
      <TopBar active="Banks" />
      <section className="b-dark b-head"><div className="in"><div className="lead">
        <div className="sk dark" style={{ width: 120, height: 14 }} />
        <div className="sk dark" style={{ width: "min(420px, 80%)", height: 40, marginTop: 14 }} />
        <div className="sk dark" style={{ width: "min(520px, 95%)", height: 18, marginTop: 18 }} />
      </div></div></section>
      <section className="b-sec b-inner"><div className="b-card">
        {Array.from({ length: 8 }).map((_, k) => <div className="sk" key={k} style={{ height: 22, margin: "18px 0", width: `${92 - (k % 3) * 14}%` }} />)}
      </div></section>
    </>
  );
}
