import { BrandPage } from "@/components/Chrome";
import AnalysisIndex from "@/components/AnalysisIndex";
import { ANALYSES } from "@/lib/analyses";

export const metadata = { title: "Analysis — Sanara Intelligence" };

/** Analysis: choose a dataset and a company. Each analysis has its own overview and lenses. */
export default function Analysis() {
  return (
    <BrandPage active="Analysis" wide kicker="Analysis"
      title={<>Charts built from what the reports <span className="b-em" style={{ color: "var(--lime)" }}>print</span></>}
      lede="Choose a dataset and a company. Each analysis reads one company’s reports through several lenses, with every figure linked to its page."
      meta={<>Analyses available<br /><b>{ANALYSES.length}</b></>}>
      <AnalysisIndex rows={ANALYSES} />
      <p className="ds-note">More companies are added as each dataset moves from pilot to coverage. Figures marked not reviewed have not yet been checked by a reviewer.</p>
    </BrandPage>
  );
}
