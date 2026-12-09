import { Link } from "next-view-transitions";
import { BrandPage } from "@/components/Chrome";
import { SETS } from "@/lib/analysisData";
import { TX } from "@/lib/transition";

export const metadata = { title: "Topics — Sanara Intelligence" };

/** Topics: one page per subject, comparing the companies covered in it. Replaces Datasets and Analysis. */
export default function Topics() {
  return (
    <BrandPage active="Topics" wide kicker="Topics"
      title={<>What the reports print, <span className="b-em" style={{ color: "var(--lime)" }}>compared</span></>}
      lede="Each topic compares the companies covered in it, with the definitions behind every figure. For one company’s figures, open its page under Companies."
      meta={<>Topics<br /><b>{SETS.length + 3}</b></>}>
      <div className="ds-grid">
        <Link className="ds-card" href="/topics/transition/">
          <div className="k"><span>Coal and mining</span><em>{Object.keys(TX.companies).length} companies</em></div>
          <h3>Transition: who is moving away from coal</h3>
          <div className="more">Open <span aria-hidden>→</span></div>
        </Link>
        <Link className="ds-card" href="/topics/coal-power/">
          <div className="k"><span>Coal and mining</span><em>Outside data</em></div>
          <h3>Coal power in Indonesia: who owns it, what is still being built</h3>
          <div className="more">Open <span aria-hidden>→</span></div>
        </Link>
        <Link className="ds-card" href="/topics/coal-finance/">
          <div className="k"><span>Coal and mining</span><em>Outside data</em></div>
          <h3>Who finances coal power</h3>
          <div className="more">Open <span aria-hidden>→</span></div>
        </Link>
        {SETS.map((s) => (
          <Link className="ds-card" href={`/topics/${s.slug}/`} key={s.slug}>
            <div className="k"><span>{s.industry}</span><em>{Object.keys(s.data).length} {Object.keys(s.data).length === 1 ? s.subject : s.subject === "bank" ? "banks" : "companies"}</em></div>
            <h3>{s.name}</h3>
            <div className="more">Open <span aria-hidden>→</span></div>
          </Link>
        ))}
      </div>
    </BrandPage>
  );
}
