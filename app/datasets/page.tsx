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
  const live = DATASETS.filter((d) => d.status === "live");
  const dev = DATASETS.filter((d) => d.status !== "live").sort((a, b) => Number(!!b.pilot) - Number(!!a.pilot));
  return (
    <BrandPage active="Datasets" kicker="Datasets" wide
      title={<>What we <span className="b-em" style={{ color: "var(--lime)" }}>collect</span></>}
      lede="Each dataset is a fixed list of datapoints on one subject, collected the same way for every company it applies to."
      meta={<><b>{live.length}</b> live<br /><b>{dev.length}</b> in development</>}>
      <div className="ds-grid" data-reveal="stagger">
        {live.map((d) => (
          <Link className="ds-card" href={d.href} key={d.slug}>
            <div className="k"><span>Dataset</span><em className="live">Live</em></div>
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
      <h3 className="ds-h" data-reveal>In development</h3>
      <div className="ds-grid" data-reveal="stagger">
        {dev.map((d) => (
          <Link className="ds-card dev" href={d.href} key={d.slug}>
            <div className="k"><span>Dataset</span><em className={d.pilot ? "pilot" : undefined}>{d.pilot ? "Pilot under way" : "In development"}</em></div>
            <h3>{d.name}</h3>
            <p>{d.summary}</p>
            {d.pilot
              ? <dl><div><dt>Datapoints drafted</dt><dd>{d.pilot.datapoints}</dd></div><div><dt>Pilot company</dt><dd>{d.pilot.company}</dd></div><div><dt>Applies to</dt><dd>{d.industries.join(", ")}</dd></div></dl>
              : <dl><div><dt>Applies to</dt><dd>{d.industries.join(", ")}</dd></div></dl>}
            <div className="more">{d.pilot ? "View progress" : "Planned scope"} <span aria-hidden>→</span></div>
          </Link>
        ))}
      </div>
      <p className="ds-note">Datasets in development have no published company data yet. Each is published with its definitions first; a dataset under pilot shows its definitions and progress while one company is worked through.</p>
    </BrandPage>
  );
}
