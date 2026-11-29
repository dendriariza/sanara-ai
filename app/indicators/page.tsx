import { getData } from "@/lib/data";
import { BrandPage } from "@/components/Chrome";
import { RowSearch } from "@/components/RowTools";
import { groupOf, isActive } from "@/lib/disclosure";
import { DATASETS } from "@/lib/datasets";
import { Link } from "next-view-transitions";
import wgj from "@/lib/wgj/definitions.json";

export const revalidate = 300; // ISR: pages refresh from the database every 5 minutes

export default async function Indicators() {
  const inds = (await getData().listIndicators()).filter(isActive);
  const groups: { name: string; rows: typeof inds }[] = [];
  for (const i of inds) {
    const g = groupOf(i), last = groups[groups.length - 1];
    if (last && last.name === g) last.rows.push(i); else groups.push({ name: g, rows: [i] });
  }
  const unit = (i: any) => i.unit_default ?? (i.value_type === "boolean" ? "Yes / No" : i.value_type === "numeric" ? "number" : "text");
  return (
    <BrandPage active="Datasets" kicker={<><Link href="/datasets/">Datasets</Link> / {DATASETS[0].name} · v1.0</>} wide
      title={<>The {inds.length} <span className="b-em" style={{ color: "var(--lime)" }}>datapoints</span></>}
      lede="The datapoints assessed in each report, with definition, disclosure rule and reference standard."
      meta={<><b>{groups.length}</b> {groups.length === 1 ? "category" : "categories"}<br /><b>{inds.length}</b> datapoints per company</>}>
      <div className="b-card">
        <div className="b-pin"><div className="who"><b>Datapoints</b><span>{inds.length} in {groups.length} {groups.length === 1 ? "category" : "categories"}</span></div><RowSearch /></div>
        {groups.map((g) => (
          <div className="ev-group" key={g.name} data-reveal>
            <h3>{g.name}</h3>
            {g.rows.map((i) => {
              const x = i as any;
              return (
                <details className="ev" key={i.indicator_id} data-q={`${i.indicator_id} ${i.label} ${i.definition ?? ""}`.toLowerCase()}>
                  <summary>
                    <span className="id">{i.indicator_id}</span>
                    <span className="nm">{i.label}</span>
                    <span className="vl dim">{unit(x)}</span>
                    <span className="pg">{x.scope || ""}</span>
                  </summary>
                  <div className="drawer">
                    {i.definition && <div className="q" style={{ fontSize: 19 }}>{i.definition}</div>}
                    <div className="s">
                      {x.scoring_rule && <><b>Counts as disclosed when:</b> {x.scoring_rule}<br /></>}
                      {x.allowed_values && <><b>Allowed values:</b> {x.allowed_values}<br /></>}
                      {(x.typical_reference || (i.gri ?? []).length > 0) && <><b>Usually found under:</b> {x.typical_reference || (i.gri ?? []).join(", ")}</>}
                    </div>
                  </div>
                </details>
              );
            })}
          </div>
        ))}
        {/* Version 2.1, in pilot on coal companies: the transition module and the changes that make four datapoints sector-neutral.
            Written by taxonomy/workers-green-jobs/build_definitions.py; it moves into the database when the pilot is reviewed. */}
        <div className="ev-group" data-reveal>
          <h3>Transition · coal mining · pilot</h3>
          {wgj.datapoints.map((d) => (
            <details className="ev" key={d.id} data-q={`${d.id} ${d.name} ${d.definition}`.toLowerCase()}>
              <summary>
                <span className="id">{d.id}</span>
                <span className="nm">{d.name}</span>
                <span className="vl dim">{d.unit}</span>
                <span className="pg">{d.scope}</span>
              </summary>
              <div className="drawer">
                <div className="q" style={{ fontSize: 19 }}>{d.definition}</div>
                <div className="s"><b>Counts as disclosed when:</b> {d.rule}<br /><b>Allowed values:</b> {d.allowed}</div>
              </div>
            </details>
          ))}
        </div>
      </div>
      <p className="ds-note">The transition datapoints are a pilot, read so far for one coal company. Outside banking, {wgj.amendments[0].id} do not apply, so a coal company is measured against {wgj.base.applicableOutsideBanking} of the {wgj.base.datapoints}. <Link href="/analysis/">See the analyses built from this dataset</Link>.</p>
    </BrandPage>
  );
}
