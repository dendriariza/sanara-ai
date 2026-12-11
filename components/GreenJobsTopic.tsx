import { Link } from "next-view-transitions";
import { ChartCard, type Chart } from "@/components/AnalysisCharts";
import T from "@/lib/wgj/topic.json";

/** Workers and Green Jobs, across companies: one argument in seven steps. Every figure comes from lib/wgj/topic.json
 *  (pipeline/wgj_topic_build.py). The unit is a role a report names, never a headcount; the four layers keep one colour throughout. */
type Counts = { required: number; operations: number; transition: number; governance: number };
type LayerKey = keyof Counts;
type Role = { role: string; layer: string; group: string; mentions: number; pages: number[] };
type Co = { name: string; year: number; layers: Counts; groups: Record<string, number>; roles: Role[] };
type Stage = { disclosed: number; of: number; status: string } | null;
const CO = T.companies as unknown as Record<string, Co>;
const COLOR: Record<LayerKey, string> = { required: "#2a78d6", operations: "#1baf7a", transition: "#eb6834", governance: "#b9c2b7" };
const LAYERS = T.layers as { key: LayerKey; name: string; groups: string[] }[];
const n = (v: number | null | undefined) => (v == null ? "–" : v.toLocaleString("en-US"));
const total = (c: Counts) => c.required + c.operations + c.transition + c.governance;
const co = (t: string, hash = "") => <Link href={`/companies/${t.toLowerCase()}/workers-green-jobs/${hash}`}>{t}</Link>;
const list = (ts: string[]) => (ts.length ? ts.map((t, i) => <span key={t}>{i > 0 && ", "}{co(t)}</span>) : <span className="dim">none</span>);
const Dot = ({ k }: { k: LayerKey }) => <i style={{ display: "inline-block", width: 10, height: 10, borderRadius: 3, background: COLOR[k], marginRight: 6 }} />;
const Key = () => <p className="ds-note" style={{ marginTop: 10 }}>{LAYERS.map((l) => <span key={l.key} style={{ marginRight: 18, whiteSpace: "nowrap" }}><Dot k={l.key} />{l.name}</span>)}</p>;
const Context = () => <span className="an-label an-label-pending">Context</span>;
const shade = (v: number, k: LayerKey) => (v ? { background: COLOR[k] + (v >= 4 ? "66" : v >= 2 ? "40" : "22"), color: "var(--ink)" } : undefined);

export const GJ_SECTIONS = [["findings", "Findings"], ["yardstick", "What counts"], ["work", "What exists"], ["moving", "Is it moving"], ["business", "Backed by the business"],
  ["people", "Who does the work"], ["follow", "Can workers follow"], ["standing", "Where each stands"]];
export const GJ_QUESTION = T.question;

export default function GreenJobsTopic({ compare }: { compare: Chart[] }) {
  const max = Math.max(...T.order.map((t) => total(CO[t].layers)));
  const trend: Chart = {
    id: "gj_trend", title: `Roles named each year, ${T.trend.companies.length} companies with a report every year`, kind: "stack", unit: "roles named", badge: "Screened · not reviewed",
    x: T.trend.years.map(String), method: "", sources: [],
    series: LAYERS.map((l, i) => ({ key: l.key, label: l.name, slot: [1, 3, 2, 7][i], values: (T.trend.layers as Record<string, number[]>)[l.key] })),
    lenses: { all: { emph: ["required", "operations", "transition"], reading: `Named roles roughly doubled. The growth is in required posts, environmental operations and ESG units; transition roles were ${T.trend.layers.transition[0]} in ${T.trend.years[0]} and ${T.trend.layers.transition[T.trend.layers.transition.length - 1]} in ${T.trend.years[T.trend.years.length - 1]}.` } },
    caveat: `Only companies with a report for every year are counted, so the years compare like with like: ${T.trend.companies.join(", ")}. Part of the rise is reports getting longer and more detailed, not new posts.`,
  };
  const P = T.provinces, yrs = P[0].years, sum = (k: "mining" | "utilities") => yrs.map((_, i) => Math.round(P.reduce((a, p) => a + (p[k][i] ?? 0), 0) / 1000));
  const jobs: Chart = {
    id: "gj_jobs", title: "Jobs in the five coal provinces: mining against electricity, gas, water and waste", kind: "line", unit: "thousand workers", badge: "Context · BPS",
    x: yrs.map(String), method: "", sources: [],
    series: [{ key: "mining", label: "Mining and quarrying", slot: 8, values: sum("mining") }, { key: "util", label: "Electricity, gas, water and waste", slot: 3, values: sum("utilities") }],
    lenses: { all: { reading: `Mining employment in ${P.map((p) => p.province).join(", ")} is still rising. The sectors closest to green work employ about one person for every ${Math.round(sum("mining")[yrs.length - 1] / sum("utilities")[yrs.length - 1])} in mining, and have barely grown.` } },
    caveat: "BPS Sakernas, August round, workers aged 15 and over by province and sector. Mining and quarrying includes all minerals and quarrying, not coal alone.",
  };
  const edu = T.bps.education as { year: number; shares: Record<string, { workers: number; seniorHighOrAbove: number; vocationalHigh: number; tertiary: number }> } | null;
  const wage = T.bps.wage as { year: number; provinces: Record<string, number | string>[] } | null;
  const WAGE = [["mining", "Mining"], ["electricity", "Electricity and gas"], ["water", "Water and waste"], ["manufacturing", "Manufacturing"], ["construction", "Construction"], ["farming", "Farming"], ["all", "All sectors"]];
  const EDU = [["mining", "Mining and quarrying"], ["electricity", "Electricity and gas"], ["water", "Water, waste and recycling"], ["manufacturing", "Manufacturing"], ["construction", "Construction"], ["all", "All sectors"]];
  const people = compare.filter((c) => ["peer_outsourced", "peer_training", "peer_women", "peer_women_mgmt", "peer_disclosure"].includes(c.id));
  const resk = T.ladder[5];
  return (
    <>
      <section id="findings">
        <h3 className="ds-h">Findings</h3>
        <div className="b-card"><ol style={{ margin: 0, paddingLeft: 20, display: "grid", gap: 10 }}>{T.findings.map((f, i) => <li key={i}>{f}</li>)}</ol></div>
        <p className="ds-note">Computed from {T.reports} reports of {T.order.length} companies, 2022 to 2025. A role here is a post or a unit a report names, found by keyword search in English and Indonesian: it shows the report names this kind of work, <b>not how many people do it</b>. Reports almost never print green headcounts.</p>
      </section>

      <section id="yardstick">
        <h3 className="ds-h">1. What counts as green work here</h3>
        <div className="b-card" style={{ display: "grid", gap: 12 }}>
          <p style={{ margin: 0 }}>Indonesia’s Green Workforce Development Roadmap (2025) defines green jobs as work that preserves or restores the environment and promotes decent work, and counts them by the <b>tasks</b> of each occupation. On that count about 2.6% of Indonesian workers were in green jobs in 2022.</p>
          <p style={{ margin: 0 }}>The task count uses a World Bank dictionary of green terms matched to the task descriptions of each occupation (Granata and Posadas, 2024): 36 occupations count as green and a further 91 as green-potential. This page classifies each role a company names with those scores, next to the share of the occupation’s skills that ESCO, the European skills classification, labels green.</p>
          <p style={{ margin: 0 }}>Companies do not use the words “green jobs”, so SANARA sorts the roles it finds into four layers by <b>why the post exists</b>:</p>
          <ul style={{ margin: 0, paddingLeft: 18, display: "grid", gap: 6 }}>
            <li><Dot k="required" /><b>Required by regulation.</b> A rule names the post itself. {Object.values(T.basis).join(" ")}</li>
            <li><Dot k="operations" /><b>Green operations.</b> Environmental work a mine does to operate: environmental management, reclamation, water and waste. Much of it is a licence condition, but the rule requires the work, not a named post.</li>
            <li><Dot k="transition" /><b>Transition.</b> Work that exists because the business is changing: renewables, decarbonisation and carbon accounting, new green industries, reskilling.</li>
            <li><Dot k="governance" /><b>Governance and reporting.</b> ESG and sustainability units. Kept apart: an ESG division is not evidence that the business is changing.</li>
          </ul>
        </div>
        <p className="ds-note">The two classifications disagree, and the page shows both. Of the roles matched to an occupation:</p>
        <div className="b-card" style={{ overflowX: "auto", marginTop: 14 }}>
          <table className="data">
            <thead><tr><th>ESCO (share of skills labelled green)</th><th>World Bank (green tasks)</th><th className="num">Roles</th><th>Occupations matched</th></tr></thead>
            <tbody>{T.methods.map((m) => <tr key={m.esco + m.worldBank}><td>{m.esco}</td><td>{m.worldBank}</td><td className="num">{m.roles}</td><td className="dim">{m.examples.join(", ")}</td></tr>)}</tbody>
          </table>
        </div>
        <p className="ds-note">Sustainability and ESG managers are core green in ESCO and zero in the World Bank scores: their occupation groups (policy and planning managers) have no green wording in their official task descriptions. The matches are SANARA’s and not reviewed.</p>
      </section>

      <section id="work">
        <h3 className="ds-h">2. What green work exists</h3>
        <p className="ds-note" style={{ marginTop: -6 }}>Roles each company’s latest report names, by layer. A company with only blue and green is complying and operating, not transitioning.</p>
        <Key />
        <div className="b-card" style={{ overflowX: "auto", marginTop: 14 }}>
          <table className="data">
            <thead><tr><th>Company</th><th style={{ width: "46%" }}>Roles named</th>{LAYERS.map((l) => <th key={l.key} className="num">{l.name.split(" ")[0]}</th>)}</tr></thead>
            <tbody>{T.order.map((t) => { const c = CO[t]; return (
              <tr key={t}><td>{co(t)} <span className="dim">{c.year}</span></td>
                <td><div style={{ display: "flex", gap: 2, height: 16 }} role="img" aria-label={LAYERS.map((l) => `${l.name} ${c.layers[l.key]}`).join(", ")}>
                  {LAYERS.map((l) => c.layers[l.key] > 0 && <span key={l.key} title={`${l.name}: ${c.layers[l.key]}`} style={{ width: `${(100 * c.layers[l.key]) / max}%`, background: COLOR[l.key], borderRadius: 4 }} />)}
                  {total(c.layers) === 0 && <span className="dim" style={{ fontSize: 12 }}>none named</span>}</div></td>
                {LAYERS.map((l) => <td key={l.key} className="num">{c.layers[l.key] || <span className="dim">0</span>}</td>)}</tr>); })}</tbody>
          </table>
        </div>
        <h4 className="ds-note" style={{ fontWeight: 500, color: "var(--ink)" }}>Where each company’s green work sits</h4>
        <div className="b-card" style={{ overflowX: "auto", marginTop: 14 }}>
          <table className="data tx-grid">
            <thead>
              <tr><th />{LAYERS.map((l) => <th key={l.key} colSpan={l.groups.length} style={{ textAlign: "center", borderBottom: `3px solid ${COLOR[l.key]}` }}>{l.name}</th>)}</tr>
              <tr><th>Company</th>{LAYERS.flatMap((l) => l.groups.map((g) => <th key={g} style={{ textAlign: "center", fontSize: 11, fontWeight: 400, whiteSpace: "normal", lineHeight: 1.25, padding: "6px 4px", minWidth: 64, textTransform: "none", letterSpacing: 0 }}>{g}</th>))}</tr>
            </thead>
            <tbody>{T.order.map((t) => (
              <tr key={t}><td>{co(t)}</td>{LAYERS.flatMap((l) => l.groups.map((g) => { const v = CO[t].groups[g] ?? 0, rs = CO[t].roles.filter((r) => r.group === g);
                return <td key={g} className="tx-g"><span className={v ? "tx-cell" : "tx-cell tx-none"} style={{ padding: "6px 4px", ...shade(v, l.key) }} title={rs.map((r) => `${r.role} (p. ${r.pages.join(", ")})`).join("; ")}>{v || "·"}</span></td>; }))}</tr>))}</tbody>
            <tfoot><tr><td className="dim">Companies naming one</td>{LAYERS.flatMap((l) => l.groups.map((g) => <td key={g} className="tx-g dim">{T.order.filter((t) => CO[t].groups[g]).length}</td>))}</tr></tfoot>
          </table>
        </div>
        <p className="ds-note">Each cell: roles the latest report names in that area; hover for the roles and pages. Phrases that name the same post in English and Indonesian are counted once where the screen can tell.</p>
      </section>

      <section id="moving">
        <h3 className="ds-h">3. Is it moving?</h3>
        <div className="an-charts"><ChartCard c={trend} lensKey="all" /></div>
        <h4 className="ds-note" style={{ fontWeight: 500, color: "var(--ink)" }}>How far up the ladder the reports go</h4>
        <div className="b-card" style={{ overflowX: "auto", marginTop: 14 }}>
          <table className="data">
            <thead><tr><th>The latest report…</th><th className="num">Companies</th><th style={{ width: "30%" }} /><th>Which</th></tr></thead>
            <tbody>{T.ladder.map((l) => (
              <tr key={l.rung}><td>{l.rung}</td><td className="num">{l.companies.length} of {l.of}</td>
                <td><div style={{ height: 12, borderRadius: 4, background: "#eef1eb" }}><div style={{ width: `${(100 * l.companies.length) / l.of}%`, height: 12, borderRadius: 4, background: "var(--teal)" }} /></div></td>
                <td className="dim">{l.companies.length > 8 ? `${l.companies.length} companies` : list(l.companies)}</td></tr>))}</tbody>
          </table>
        </div>
        <p className="ds-note">The first five rungs come from the keyword screen of {T.order.length} companies; the last three from the datapoint reading of the {T.ladder[5].of} coal companies’ reports. Both are not reviewed.</p>
      </section>

      <section id="business">
        <h3 className="ds-h">4. Is it backed by the business?</h3>
        <p className="ds-note" style={{ marginTop: -6 }}>Each company’s evidence on the <Link href="/topics/transition/">Transition</Link> stages, the pages its latest report writes about renewable energy, and the transition roles it names. Reports describe new businesses at length and rarely name who works on them.</p>
        <div className="b-card" style={{ overflowX: "auto", marginTop: 14 }}>
          <table className="data tx-grid">
            <thead><tr><th>Company</th>{["Says", "Funds", "Builds", "Hires", "Trains"].map((s) => <th key={s} style={{ textAlign: "center" }}>{s}</th>)}<th className="num">Pages on renewables</th><th>Transition roles named</th></tr></thead>
            <tbody>{T.strategy.map((s) => (
              <tr key={s.ticker}><td>{co(s.ticker)}</td>
                {(["says", "funds", "builds", "hires", "trains"] as const).map((k) => { const st = (s.stages as Record<string, Stage>)[k];
                  return <td key={k} className="tx-g">{st ? <Link href={`/companies/${s.ticker.toLowerCase()}/transition/#${k}`} className={`tx-cell tx-${st.status}`}>{st.disclosed}/{st.of}</Link> : <span className="dim">–</span>}</td>; })}
                <td className="num">{s.pagesRenewables} <span className="dim">of {s.reportPages}</span></td>
                <td>{s.transitionRoles.length ? s.transitionRoles.join("; ") : <span className="dim">none</span>}</td></tr>))}</tbody>
          </table>
        </div>
        <p className="ds-note">Stage cells: datapoints the latest report gives, out of those the stage asks for. A page counts when it uses a renewable-energy term at least once.</p>
      </section>

      <section id="people">
        <h3 className="ds-h">5. Who does the work, and who bears the change?</h3>
        <p className="ds-note" style={{ marginTop: -6 }}>The workers the reports say least about are often the majority. Outsourced and contractor workers carry much of the mining and the environmental work; training hours are the channel reskilling would run through. {resk.companies.length} of {resk.of} companies report reskilling or just transition for their workers{resk.companies.length ? <> ({list(resk.companies)})</> : null}.</p>
        <p className="ds-note">One bar per company whose report prints the figure; companies that do not print it are listed under each chart, never shown as zero.</p>
        <div className="an-charts" style={{ marginTop: 14 }}>{people.map((c) => <ChartCard key={c.id} c={c} lensKey={Object.keys(c.lenses)[0] ?? ""} />)}</div>
      </section>

      <section id="follow">
        <h3 className="ds-h">6. Can workers and districts follow?</h3>
        <p className="ds-note" style={{ marginTop: -6 }}><Context /> The labour market around the mines, from BPS and GEM. These are sector and district figures, not the companies’ own workers.</p>
        <div className="an-charts" style={{ marginTop: 14 }}><ChartCard c={jobs} lensKey="all" /></div>
        {edu && <>
          <h4 className="ds-note" style={{ fontWeight: 500, color: "var(--ink)" }}>Schooling of workers, by sector, {edu.year}</h4>
          <div className="b-card" style={{ overflowX: "auto", marginTop: 14 }}>
            <table className="data">
              <thead><tr><th>Sector</th><th className="num">Workers</th><th className="num">Senior high school or above</th><th className="num">Vocational high school</th><th className="num">Diploma or university</th></tr></thead>
              <tbody>{EDU.filter(([k]) => edu.shares[k]).map(([k, name]) => { const r = edu.shares[k]; return <tr key={k}><td>{name}</td><td className="num">{n(r.workers)}</td><td className="num">{r.seniorHighOrAbove}%</td><td className="num">{r.vocationalHigh}%</td><td className="num">{r.tertiary}%</td></tr>; })}</tbody>
            </table>
          </div>
          <p className="ds-note">{edu.shares.mining.seniorHighOrAbove}% of mining and quarrying workers finished senior high school or more, against {edu.shares.electricity.seniorHighOrAbove}% in electricity and gas, the sector renewable jobs sit in. A move from the pit to the power sector asks for more schooling than most mining workers have. BPS Sakernas, August {edu.year}, national; mining includes small-scale quarrying.</p>
        </>}
        {wage && <>
          <h4 className="ds-note" style={{ fontWeight: 500, color: "var(--ink)" }}>What leaving the mine costs: average monthly wage by sector, coal provinces, {wage.year}</h4>
          <div className="b-card" style={{ overflowX: "auto", marginTop: 14 }}>
            <table className="data">
              <thead><tr><th>Province</th>{WAGE.map(([, name]) => <th key={name} className="num">{name}</th>)}<th className="num">Electricity against mining</th></tr></thead>
              <tbody>{wage.provinces.map((w) => <tr key={w.province}><td>{w.province}</td>{WAGE.map(([k]) => <td key={k} className="num">{w[k] != null ? (Number(w[k]) / 1e6).toFixed(1) : "–"}</td>)}<td className="num">{Math.round(100 * (Number(w.electricity) / Number(w.mining) - 1))}%</td></tr>)}</tbody>
            </table>
          </div>
          <p className="ds-note">Rp million a month, average net wage of employees. Mining pays more than every sector compared in each coal province, so for most mine workers a move into the sectors closest to green work is a pay cut. BPS Sakernas, August {wage.year}; mining and quarrying as a whole, not coal alone.</p>
        </>}
        <h4 className="ds-note" style={{ fontWeight: 500, color: "var(--ink)" }}>Mine occupations in the World Bank green-task scores</h4>
        <div className="b-card" style={{ overflowX: "auto", marginTop: 14 }}>
          <table className="data">
            <thead><tr><th>Occupation (ISCO-08)</th><th>Tier</th><th className="num">Tasks with a green term</th><th className="num">with a green or green-potential term</th></tr></thead>
            <tbody>{T.mineOccupations.map((o) => <tr key={o.isco}><td>{o.occupation} <span className="dim">{o.isco}</span></td><td>{o.tier}</td><td className="num">{o.narrow != null ? `${o.narrow}%` : "–"}</td><td className="num">{o.broad != null ? `${o.broad}%` : "0%"}</td></tr>)}</tbody>
          </table>
        </div>
        <p className="ds-note">Green-potential means some of the occupation’s tasks could become green with a change of technology or practice; it does not mean the job is green today. Miners, plant operators and drivers are green-potential; mining engineers and earthmoving operators score zero. Granata and Posadas (2024), Appendix E.</p>
        <h4 className="ds-note" style={{ fontWeight: 500, color: "var(--ink)" }}>Mine jobs with an end date, against what the company says about transition work</h4>
        <div className="b-card" style={{ overflowX: "auto", marginTop: 14 }}>
          <table className="data">
            <thead><tr><th>Company</th><th className="num">Workers at its mines (GEM)</th><th className="num">at mines whose licence ends by {T.horizon}</th><th>Districts</th><th className="num">Transition roles named</th><th>Reports reskilling</th></tr></thead>
            <tbody>{[...T.licence].sort((a, b) => b.licenceEnding - a.licenceEnding).filter((l) => l.mineWorkforce > 0).map((l) => (
              <tr key={l.ticker}><td>{co(l.ticker)}</td><td className="num">{n(l.mineWorkforce)}</td><td className="num">{n(l.licenceEnding)}</td><td className="dim">{l.districts.join(", ") || "–"}</td><td className="num">{l.transitionRoles}</td><td>{l.reskilling ? "Yes" : <span className="dim">not found</span>}</td></tr>))}</tbody>
          </table>
        </div>
        <p className="ds-note">GEM’s workforce figures are partly modelled, and its closing year is usually the licence end; licences are often extended. Read the end date as when a decision falls due, not a closure. District dependence is in the coal regions table below.</p>
      </section>

      <section id="standing">
        <h3 className="ds-h">7. Where each company stands</h3>
        <p className="ds-note" style={{ marginTop: -6 }}>The page’s columns side by side. No score is computed: the columns measure different things, and several are blank where the report prints nothing.</p>
        <div className="b-card" style={{ overflowX: "auto", marginTop: 14 }}>
          <table className="data">
            <thead><tr><th>Company</th>{LAYERS.map((l) => <th key={l.key} className="num"><Dot k={l.key} />{l.name.split(" ")[0]}</th>)}{[`Transition stages with evidence, of 5`, "Outsourced share of workers", "Training hours per employee", "Reports reskilling", `Mine workers, licence ends by ${T.horizon}`].map((h) => <th key={h} className="num" style={{ whiteSpace: "normal", lineHeight: 1.25, minWidth: 90, textTransform: "none", letterSpacing: 0, fontSize: 12 }}>{h}</th>)}</tr></thead>
            <tbody>{T.standing.map((s) => (
              <tr key={s.ticker}><td>{co(s.ticker)}</td>{LAYERS.map((l) => <td key={l.key} className="num">{(s.layers as Counts)[l.key] || <span className="dim">0</span>}</td>)}
                <td className="num">{s.stagesWithEvidence}</td><td className="num">{s.outsourcedShare != null ? `${s.outsourcedShare}%` : <span className="dim">not printed</span>}</td>
                <td className="num">{s.trainingHours ?? <span className="dim">not printed</span>}</td><td className="num">{s.reskilling == null ? <span className="dim">–</span> : s.reskilling ? "Yes" : <span className="dim">not found</span>}</td>
                <td className="num">{s.licenceEnding == null ? <span className="dim">–</span> : n(s.licenceEnding)}</td></tr>))}</tbody>
          </table>
        </div>
        <p className="ds-note">Roles and stages: latest report. Outsourced share and training hours: 2025 reports that print them. Everything on this page is machine-read and not reviewed.</p>
      </section>
    </>
  );
}
