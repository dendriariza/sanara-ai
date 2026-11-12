import { Link } from "next-view-transitions";
import { BrandPage } from "@/components/Chrome";
import { getData } from "@/lib/data";
import { groupOf, isActive } from "@/lib/disclosure";
import { DATASETS } from "@/lib/datasets";

export const revalidate = 300;
export const metadata = { title: "Datasets — Sanara Intelligence" };

export default async function Datasets() {
  const inds = (await getData().listIndicators()).filter(isActive);
  const groups = [...new Set(inds.map(groupOf))];
  return (
    <BrandPage active="Datasets" kicker="Datasets" wide
      title={<>What we <span className="b-em" style={{ color: "var(--lime)" }}>collect</span></>}
      lede="Each dataset is a fixed list of datapoints on one subject, collected the same way for every company it applies to."
      meta={<><b>{DATASETS.length}</b> {DATASETS.length === 1 ? "dataset" : "datasets"}</>}>
      <div className="ds-grid" data-reveal="stagger">
        {DATASETS.map((d) => (
          <Link className="ds-card" href={d.href} key={d.slug}>
            <div className="k">Dataset</div>
            <h3>{d.name}</h3>
            <p>{d.summary}</p>
            <dl>
              <div><dt>Datapoints</dt><dd>{inds.length}</dd></div>
              <div><dt>Categories</dt><dd>{groups.length}</dd></div>
              <div><dt>Applies to</dt><dd>{d.industries.join(", ")}</dd></div>
            </dl>
            <div className="more">View the datapoints <span aria-hidden>→</span></div>
          </Link>
        ))}
      </div>
      <p className="ds-note">More datasets will be added. Each one is published with its definitions before any company data.</p>
    </BrandPage>
  );
}
