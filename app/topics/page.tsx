import { Link } from "next-view-transitions";
import { BrandPage } from "@/components/Chrome";
import { SETS } from "@/lib/analysisData";

export const metadata = { title: "Topics — Sanara Intelligence" };

/** Topics: one page per subject, comparing the companies covered in it. Replaces Datasets and Analysis. */
export default function Topics() {
  return (
    <BrandPage active="Topics" wide kicker="Topics"
      title={<>What the reports print, <span className="b-em" style={{ color: "var(--lime)" }}>compared</span></>}
      lede="Each topic compares the companies covered in it, with the definitions behind every figure. For one company’s figures, open its page under Companies."
      meta={<>Topics<br /><b>{SETS.length}</b></>}>
      <div className="ds-grid">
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
