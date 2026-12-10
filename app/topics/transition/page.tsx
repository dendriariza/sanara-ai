import { Link } from "next-view-transitions";
import { BrandPage } from "@/components/Chrome";
import { STATUS, TX } from "@/lib/transition";
import { REGIONAL } from "@/lib/companyPages";
import { ChartCard } from "@/components/AnalysisCharts";
import { chart } from "@/lib/power";
import PJ from "@/lib/wgj/province_jobs.json";

export const metadata = { title: "Transition — Topics — Sanara Intelligence" };

/** The transition grid: companies by stage, shaded by how much of each stage the company's own report gives. */
type PJRow = Record<string, number | null>;
const PJP = PJ.provinces as Record<string, { years: Record<string, PJRow>; miningShare: Record<string, number | null> }>;
const PJ_PROV = ["East Kalimantan", "Central Kalimantan", "South Kalimantan", "South Sumatra", "North Kalimantan"];
const PJ_YEARS = Object.keys(PJP["Indonesia"].years).sort();
const pj = (n: string, y: string, k: string) => PJP[n]?.years[y]?.[k] ?? null;
const fmtN = (v: number | null) => (v == null ? "–" : v.toLocaleString("en-US"));
const PJ_READING = (() => {
  const a = PJ_YEARS[0], b = PJ_YEARS[PJ_YEARS.length - 1];
  const sum = (y: string) => PJ_PROV.reduce((t, n) => t + (pj(n, y, "B") ?? 0), 0);
  const x = sum(a), z = sum(b);
  return `Across the five provinces, mining and quarrying employed about ${Math.round(x / 1000)},000 people in August ${a} and ${Math.round(z / 1000)},000 in August ${b}, up ${Math.round((100 * (z - x)) / x)}%. Dependence on mining is rising, not falling.`;
})();

export default function TransitionTopic() {
  const rows = Object.entries(TX.companies).map(([t, c]) => ({ t, c, score: c.stages.reduce((a, s) => a + s.disclosed, 0) })).sort((a, b) => b.score - a.score || a.t.localeCompare(b.t));
  const ending = REGIONAL.districts.filter((d) => d.shareLicenceEnding != null && d.workforceLicenceEnding > 0).sort((a, b) => (b.shareLicenceEnding ?? 0) - (a.shareLicenceEnding ?? 0)).slice(0, 15);
  const reach = TX.stages.map((_, i) => rows.filter((r) => r.c.stages[i].disclosed > 0).length);
  return (
    <BrandPage active="Topics" wide kicker={<><Link href="/topics/">Topics</Link> / Coal and mining</>}
      title={<>Who is <span className="b-em" style={{ color: "var(--lime)" }}>moving away</span> from coal</>}
      lede="The demand side of the green-jobs transition: which coal companies show, in their own reports, that they are committing, funding, building, hiring, training and changing where people work, and whether results follow."
      meta={<>{rows.length} companies<br /><b>Not reviewed</b></>}>
      <nav className="an-switch" aria-label="Topic sections"><a href="#grid">Grid</a><a href="#ending">Where jobs face an end date</a><a href="#stages">Stages</a><a href="#reading">How to read it</a></nav>
      <section id="grid">
        <h3 className="ds-h">Companies by stage</h3>
        <p className="ds-note" style={{ marginTop: -6 }}>Each cell: datapoints the latest report gives, out of those the stage asks for. Darker means more is disclosed. Companies are ordered by total disclosed. Open a company for the figures and page references.</p>
        <div className="b-card" style={{ overflowX: "auto" }}>
          <table className="data tx-grid">
            <thead><tr><th>Company</th>{TX.stages.map((s) => <th key={s.key} style={{ textAlign: "center" }}>{s.name}</th>)}</tr></thead>
            <tbody>{rows.map(({ t, c }) => (
              <tr key={t}><td><Link href={`/companies/${t.toLowerCase()}/transition/`}>{t}</Link></td>
                {c.stages.map((s) => <td key={s.key} className="tx-g"><Link href={`/companies/${t.toLowerCase()}/transition/#${s.key}`} className={`tx-cell tx-${s.status}`} title={STATUS[s.status]}>{s.disclosed}/{s.of}</Link></td>)}</tr>
            ))}</tbody>
            <tfoot><tr><td className="dim">Companies with any evidence</td>{reach.map((n, i) => <td key={i} className="tx-g dim">{n} of {rows.length}</td>)}</tr></tfoot>
          </table>
        </div>
      </section>
      <section id="ending">
        <h3 className="ds-h">Where coal jobs face an end date</h3>
        <p className="ds-note" style={{ marginTop: -6 }}><span className="an-label an-label-pending">Context</span> Workers at operating coal mines (any owner) whose licence or contract ends by {REGIONAL.horizon}, as a share of everyone employed in the district. Districts at the top have the most work tied to mines with an end date and the least else to absorb it: where reskilling demand is likely to appear first. Sources: GEM Global Coal Mine Tracker (workforce, closing year) and BPS Sakernas {REGIONAL.source.bps.employedYear} (employment). GEM’s closing year is usually the licence end, and licences are often extended: read it as the date a decision falls due, not a closure.</p>
        <div className="b-card" style={{ overflowX: "auto", marginTop: 14 }}>
          <table className="data">
            <thead><tr><th>District</th><th className="num">Workers, licence ends by {REGIONAL.horizon}</th><th className="num">Share of district jobs</th><th className="num">All coal-mine jobs</th><th>Companies with mines there</th></tr></thead>
            <tbody>{ending.map((d) => {
              const cos = [...new Set(d.mines.flatMap((m) => m.companies))].sort();
              return <tr key={d.code}><td>{d.name}<div className="dim">{d.province.charAt(0) + d.province.slice(1).toLowerCase()}</div></td>
                <td className="num">{d.workforceLicenceEnding.toLocaleString("en-US")}</td><td className="num">{d.shareLicenceEnding}%</td><td className="num">{d.share}%</td>
                <td>{cos.length ? cos.map((t, i) => <span key={t}>{i > 0 && ", "}<Link href={`/companies/${t.toLowerCase()}/transition/#where`}>{t}</Link></span>) : <span className="dim">none covered here</span>}</td></tr>;
            })}</tbody>
          </table>
        </div>
      </section>
      <section id="province-jobs">
        <h3 className="ds-h">Mining jobs in the coal provinces are still growing</h3>
        <p className="ds-note" style={{ marginTop: -6 }}><span className="an-label an-label-pending">Context</span> Workers in mining and quarrying in the five provinces where the companies mine, August of each year. A sector count, so it cannot separate coal from other mining or green jobs from the rest; it shows whether these economies are leaning more or less on mining. Electricity and gas employ far fewer people and the province figures swing from year to year because of survey sampling, so they are given in the table only.</p>
        <div className="an-charts" style={{ marginTop: 14 }}>
          <ChartCard lensKey="all" c={chart("mining-jobs", "Workers in mining and quarrying, by coal province", "line", "Thousand workers", PJ_YEARS,
            PJ_PROV.map((n, i) => ({ key: `p${i}`, label: n, values: PJ_YEARS.map((y) => { const v = pj(n, y, "B"); return v == null ? null : Math.round(v / 100) / 10; }) })),
            "BPS Sakernas, August round, workers aged 15+ by province and sector (lapangan usaha). Cells BPS suppresses for sampling error stay empty.",
            [{ label: "BPS, Sakernas (WebAPI table 2333)", url: "https://www.bps.go.id/" }],
            PJ_READING)} />
          <ChartCard lensKey="all" c={chart("mining-share", "Mining's share of all workers, by coal province", "line", "% of workers", PJ_YEARS,
            [...PJ_PROV, "Indonesia"].map((n, i) => ({ key: `s${i}`, label: n, values: PJ_YEARS.map((y) => (PJ.provinces as Record<string, { miningShare: Record<string, number | null> }>)[n]?.miningShare[y] ?? null) })),
            "Mining and quarrying workers divided by all workers, same source and round.",
            [{ label: "BPS, Sakernas (WebAPI table 2333)", url: "https://www.bps.go.id/" }])} />
        </div>
        <div className="b-card" style={{ overflowX: "auto", marginTop: 14 }}>
          <table className="data">
            <thead><tr><th>Province</th>{PJ_YEARS.map((y) => <th key={y} className="num">Mining {y}</th>)}<th className="num">Electricity and gas {PJ_YEARS[PJ_YEARS.length - 1]}</th></tr></thead>
            <tbody>{[...PJ_PROV, "Indonesia"].map((n) => <tr key={n}><td>{n}</td>{PJ_YEARS.map((y) => <td key={y} className="num">{fmtN(pj(n, y, "B"))}</td>)}<td className="num">{fmtN(pj(n, PJ_YEARS[PJ_YEARS.length - 1], "D"))}</td></tr>)}</tbody>
          </table>
        </div>
      </section>
      <section id="stages">
        <h3 className="ds-h">What each stage asks</h3>
        <div className="b-card"><ul className="tx-items">{TX.stages.map((s, i) => {
          const items = Object.values(TX.companies)[0].stages[i].items.filter((x) => x.source === "report").map((x) => x.name);
          return <li key={s.key}><div><b>{i + 1}. {s.name}</b><div className="dim">{s.question}</div></div><div>{items.join("; ")}</div></li>;
        })}</ul></div>
      </section>
      <section id="reading">
        <h3 className="ds-h">How to read it</h3>
        <div className="b-card"><ul className="tx-items">
          <li><div><b>Disclosed, not done</b></div><div>The grid measures what the reports print. A blank cell means the report does not say, not that nothing happens. It is not a rating.</div></li>
          <li><div><b>Outside sources are beside, not inside</b></div><div>New coal mines still proposed, licences ending and reserves left, power plants by fuel and stage and captive coal (Global Energy Monitor), district dependence from GEM and BPS Sakernas, and green roles scored with ESCO appear on each company’s Transition tab but are never counted in the grid.</div></li>
          {reach[3] === 0 && <li><div><b>Hires is empty for every company</b></div><div>No report in this set counts green workers or names green roles with a headcount. The roles they mention, scored with ESCO, are listed on each company page as an outside estimate.</div></li>}
          <li><div><b>Latest year</b></div><div>Counts use each company’s latest report read; Results shows the years available so trends can be seen.</div></li>
        </ul></div>
      </section>
    </BrandPage>
  );
}
