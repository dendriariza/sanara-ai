import { Link } from "next-view-transitions";
import { BrandPage } from "@/components/Chrome";
import { ChartCard } from "@/components/AnalysisCharts";
import { POWER, chart, mw } from "@/lib/power";

export const metadata = { title: "Coal power in Indonesia — Topics — Sanara Intelligence" };

const FUELS = ["Coal", "Gas and oil", "Hydro", "Geothermal", "Solar", "Wind", "Bioenergy"];
const GROUPS = ["PLN (state)", "China-based", "Japan-based", "Korea-based", "Other foreign", "Listed coal companies we track", "Other Indonesian owners", "Unknown"];
const SHORT: Record<string, string> = { "PLN (state)": "PLN", "China-based": "China", "Japan-based": "Japan", "Korea-based": "Korea", "Other foreign": "Abroad",
  "Listed coal companies we track": "Tracked", "Other Indonesian owners": "Indonesia", Unknown: "Unknown" };
const AGES = ["under 10 years", "10 to 19 years", "20 to 29 years", "30 years or more"];

/** Indonesia's power fleet from Global Energy Monitor: what is built and planned, who owns the coal, and how much new coal serves industry. */
export default function CoalPower() {
  const n = POWER.national;
  const op = (k: string) => n.byFuel[k]?.operating ?? 0, pl = (k: string) => n.byFuel[k]?.pipeline ?? 0;
  const cap = n.coalCaptive, capShare = Math.round((100 * cap.pipeline.captive) / (cap.pipeline.captive + cap.pipeline.grid));
  const ind = Object.entries(n.captiveByIndustry).sort((a, b) => b[1].operating + b[1].pipeline - (a[1].operating + a[1].pipeline)).slice(0, 6);
  const charts = [
    chart("fleet", "Power capacity by fuel", "bars", "MW", FUELS, [{ key: "op", label: "Operating", values: FUELS.map(op) }, { key: "pl", label: "Under construction or planned", values: FUELS.map(pl) }],
      "Sum of unit capacity for every Indonesian unit in the tracker. Planned = construction, pre-construction, permitted, pre-permit and announced; shelved and cancelled units are left out.", undefined,
      `Coal is ${mw(op("Coal"))} operating; solar ${mw(op("Solar"))} and wind ${mw(op("Wind"))}.`),
    chart("captive", "New coal is mostly for industry, not the grid", "stack", "MW", ["Operating", "Under construction or planned"],
      [{ key: "c", label: "Captive (powers a smelter or industrial park)", values: [cap.operating.captive, cap.pipeline.captive] }, { key: "g", label: "Grid", values: [cap.operating.grid, cap.pipeline.grid] }],
      "A captive plant supplies its owner's own industry, such as a nickel or aluminium smelter, instead of selling to PLN's grid. Classification as published by GEM.", undefined,
      `${capShare}% of the coal capacity under construction or planned is captive.`),
    chart("industry", "Captive coal by the industry it powers (six largest)", "bars", "MW", ind.map(([k]) => k.replace("aluminum", "aluminium").replace("industrial park", "ind. park").replace("pulp & paper", "pulp, paper")), [{ key: "op", label: "Operating", values: ind.map(([, v]) => v.operating) }, { key: "pl", label: "Under construction or planned", values: ind.map(([, v]) => v.pipeline) }],
      "Captive coal units grouped by GEM's captive industry type; the six largest groups are shown. A unit serving two industries (for example aluminium and nickel) is shown under both names together."),
    chart("by-owner", "Coal power by majority owner", "bars", "MW", GROUPS.filter((g) => n.coalByGroup[g]).map((g) => SHORT[g]), [{ key: "op", label: "Operating", values: GROUPS.filter((g) => n.coalByGroup[g]).map((g) => n.coalByGroup[g].operating) }, { key: "pl", label: "Under construction or planned", values: GROUPS.filter((g) => n.coalByGroup[g]).map((g) => n.coalByGroup[g].pipeline) }],
      "Each unit is counted once, under the owner with the largest share in GEM's parent list, grouped by that owner's headquarters country. Tracked = the listed coal companies on this site; Indonesia = other Indonesian owners; Abroad = foreign owners outside China, Japan and Korea. Joint ventures are therefore shown under their largest partner only; the owner table below gives each owner's share."),
    chart("age", "Age of the operating coal fleet", "bars", "MW", AGES, [{ key: "a", label: "Operating capacity", values: AGES.map((a) => n.coalAge[a] ?? 0) }],
      "Years since the unit's start year, as of 2026. Young plants are the hardest and costliest to retire early."),
  ];
  const ours = Object.entries(POWER.companies).filter(([, c]) => c.units > 0).map(([t, c]) => ({ t, c, coalOp: c.fuels.Coal?.operating, coalPl: c.fuels.Coal?.pipeline,
    clean: Object.entries(c.fuels).filter(([f]) => !["Coal", "Gas and oil"].includes(f)).reduce((a, [, s]) => a + (s.operating?.gross ?? 0) + (s.pipeline?.gross ?? 0), 0) }));
  return (
    <BrandPage active="Topics" wide kicker={<><Link href="/topics/">Topics</Link> / Coal and mining</>}
      title={<>Coal power in <span className="b-em" style={{ color: "var(--lime)" }}>Indonesia</span></>}
      lede="Who owns Indonesia's coal power, what is still being built, and for whom: the outside picture against which the companies' transition claims are read."
      meta={<>Global Energy Monitor<br /><b>Outside estimate</b></>}>
      <nav className="an-switch" aria-label="Topic sections"><a href="#charts">Fleet</a><a href="#companies">Our companies</a><a href="#owners">Owners</a><a href="#retire">Planned retirement</a><a href="#reading">How to read it</a></nav>
      <section id="charts"><div className="an-charts">{charts.map((c) => <ChartCard key={c.id} c={c} lensKey="all" />)}</div></section>
      <section id="companies">
        <h3 className="ds-h">The companies we track</h3>
        <p className="ds-note" style={{ marginTop: -6 }}>Power plants each listed company holds a share in, matched through GEM’s ownership tree. Gross is the whole plant; at its share is the company’s equity. The same rows appear on each company’s Transition tab under Builds and Funds.</p>
        <div className="b-card" style={{ overflowX: "auto" }}><table className="data">
          <thead><tr><th>Company</th><th className="num">Coal operating, at its share</th><th className="num">Coal planned, at its share</th><th>Captive coal for its own industry</th><th className="num">Solar, wind, hydro, geothermal (any stage)</th></tr></thead>
          <tbody>{ours.map(({ t, c, coalOp, coalPl, clean }) => (
            <tr key={t}><td><Link href={`/companies/${t.toLowerCase()}/transition/#builds`}>{t}</Link></td>
              <td className="num">{coalOp ? mw(coalOp.equity) : "–"}</td><td className="num">{coalPl ? mw(coalPl.equity) : "–"}</td>
              <td>{[...new Set(c.captiveCoal.map((u) => `${u.plant} (${u.captive})`))].join("; ") || "–"}</td><td className="num">{clean ? mw(clean) : "–"}</td></tr>
          ))}</tbody>
        </table></div>
      </section>
      <section id="owners">
        <h3 className="ds-h">Largest owners of coal power</h3>
        <p className="ds-note" style={{ marginTop: -6 }}>Capacity at each owner’s share, summed over the units it holds. Only owners GEM identifies; its “unknown” shares are left out.</p>
        <div className="b-card" style={{ overflowX: "auto" }}><table className="data">
          <thead><tr><th>Owner</th><th>Headquarters</th><th className="num">Operating</th><th className="num">Planned</th><th className="num">Plants</th></tr></thead>
          <tbody>{POWER.owners.map((o) => <tr key={o.name}><td>{o.name}</td><td>{o.hq ?? "–"}</td><td className="num">{mw(o.operating)}</td><td className="num">{mw(o.pipeline)}</td><td className="num">{o.plants}</td></tr>)}</tbody>
        </table></div>
      </section>
      <section id="retire">
        <h3 className="ds-h">Operating coal units with a planned retirement year</h3>
        <p className="ds-note" style={{ marginTop: -6 }}>{n.plannedRetirement.length} units, {mw(n.plannedRetirement.reduce((a, u) => a + u.mw, 0))} of {mw(op("Coal"))} operating. Every other operating unit has no retirement year in GEM’s data.</p>
        <div className="b-card" style={{ overflowX: "auto" }}><table className="data">
          <thead><tr><th className="num">Year</th><th>Plant and unit</th><th className="num">Capacity</th><th>Owners</th></tr></thead>
          <tbody>{n.plannedRetirement.map((u, i) => <tr key={i}><td className="num">{u.year}</td><td>{u.plant}<div className="dim">{u.unit}</div></td><td className="num">{mw(u.mw)}</td><td className="dim">{u.owners}</td></tr>)}</tbody>
        </table></div>
      </section>
      <section id="reading">
        <h3 className="ds-h">How to read it</h3>
        <div className="b-card"><ul className="tx-items">
          <li><div><b>Outside data, not company disclosure</b></div><div>Everything on this page is Global Energy Monitor’s, published under CC BY 4.0. It sits beside the companies’ reports and is never counted in the transition grid.</div></li>
          <li><div><b>Utility-scale plants</b></div><div>GEM tracks utility-scale units. Small solar on mine sites or rooftops is mostly missing, so company renewable figures from reports can be higher than GEM’s.</div></li>
          <li><div><b>Ownership matching</b></div><div>A plant is matched to a company through GEM’s entity ownership tree; where a share is unknown on the way, the plant counts in gross but not at its share. Companies with no GEM entity yet (after a demerger, for example) cannot be matched.</div></li>
          <li><div><b>Planned is not built</b></div><div>Announced and pre-permit units often never go ahead; GEM marks units shelved after two years without progress and cancelled after four.</div></li>
          <li><div><b>Financing</b></div><div>Who lends to these plants: <Link href="/topics/coal-finance/">Who finances coal power</Link>.</div></li>
        </ul></div>
      </section>
    </BrandPage>
  );
}
