import { Link } from "next-view-transitions";
import type { ReactNode } from "react";
import { BrandPage } from "@/components/Chrome";
import { ChartCard } from "@/components/AnalysisCharts";
import { STATUS, TX, txFor } from "@/lib/transition";
import { SAT, SAT_SRC, satFor, FOREST, CROWDED, isolatedShare } from "@/lib/satellite";
import { BeforeAfter, YearStrip } from "@/components/SatelliteView";
import { checksFor, industryOf, LABEL, lensFor, nameOf, sectionOf, topicsOf, withLabel, type Check, type Topic } from "@/lib/companyPages";

/** The shell every company tab shares: the existing page head, with the company's tabs in the existing switch style. */
export function CompanyShell({ ticker, tab, children }: { ticker: string; tab: string; children: ReactNode }) {
  const t = ticker.toLowerCase(); const topics = topicsOf(ticker); const an = topics[0]?.an;
  const tabs = [{ key: "", name: "Overview" }, ...(txFor(ticker) ? [{ key: "transition", name: "Transition" }] : []), ...topics.map((x) => ({ key: x.set.slug, name: x.set.name })), { key: "checks", name: "Checks" }, { key: "data", name: "Documents and data" }];
  return (
    <BrandPage active="Companies" wide kicker={<><Link href="/companies/">Companies</Link> / {industryOf(ticker) || topics[0]?.set.industry || ""}</>}
      title={<>{nameOf(ticker)} <span className="b-em" style={{ color: "var(--lime)" }}>{ticker.toUpperCase()}</span></>}
      meta={an ? <>Years {Math.min(...topics.map((x) => x.an.years[0]))} to {Math.max(...topics.map((x) => x.an.years[1]))}<br />Updated {an.updated}<br /><b>Not reviewed</b></> : <>Sustainability Report 2025<br /><b>Not reviewed</b></>}>
      <nav className="an-switch" aria-label="Company sections">
        {tabs.map((x) => <Link key={x.key} href={`/companies/${t}/${x.key ? x.key + "/" : ""}`} className={x.key === tab ? "active" : undefined} scroll={false}>{x.name}</Link>)}
      </nav>
      <p className="an-banner"><b>Not reviewed.</b> Figures were read from the company’s published reports by a pilot pipeline and have not yet been checked by a reviewer. Each figure carries one label: <b>Reported</b> (the company’s report, with its page), <b>Checked</b> or <b>Differs</b> (compared with a source that is not the company), <b>Outside estimate</b> (independent, not like for like) or <b>Context</b> (not about the company). This is not a rating and not investment advice.</p>
      {children}
    </BrandPage>
  );
}

const n = (v: number | string | null | undefined, unit?: string) => v == null ? "—" : typeof v === "string" ? v : unit === "workers" ? `${v.toLocaleString("en-US")} workers` : unit === "Mt" ? `${v.toLocaleString("en-US", { maximumFractionDigits: 2 })} Mt` : v.toLocaleString("en-US", { maximumFractionDigits: 0 }) + (unit === "tCO2e" ? " tCO₂e" : "");

/** Report against outside source, one row per comparison, in the site's data-table style. */
export function CheckTable({ rows, showTopic }: { rows: Check[]; showTopic?: boolean }) {
  if (!rows.length) return <p className="ds-note">No outside comparison applies to this topic yet.</p>;
  return (
    <div className="b-card" style={{ overflowX: "auto" }}>
      <table className="data">
        <thead><tr><th>What is compared</th><th>Year</th><th className="num">Report</th><th className="num">Outside source</th><th>Result</th><th>Why</th></tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              <td>{r.item}{showTopic && <div className="dim">{r.topic === "climate-emissions" ? "Climate and emissions" : r.topic === "transition" ? "Transition" : r.topic === "green-project-financing" ? "Green project financing" : "Workers and green jobs"}</div>}</td>
              <td className="dim">{r.year ?? "—"}</td>
              <td className={typeof r.report === "string" ? undefined : "num"}>{n(r.report, r.unit)}{r.reportRef && <div className="dim">{r.reportRef}</div>}</td>
              <td className={typeof r.outside === "string" ? undefined : "num"}>{n(r.outside, r.unit)}{r.outsideBasis && <div className="dim">{r.outsideBasis}</div>}</td>
              <td><span className={`an-label an-label-${r.label}`}>{LABEL[r.label]}</span>{r.gap != null && r.label !== "pending" && <div className="dim">{r.gap > 0 ? "+" : ""}{r.gap}%</div>}</td>
              <td className="dim">{r.reason ?? (r.label === "checked" ? "Within the threshold" : "Cause not known: worth a reviewer’s look")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** One topic for one company: what the report says, whether outside data agrees, what it means locally. */
export function TopicSections({ topic, checks }: { topic: Topic; checks: Check[] }) {
  const charts = topic.an.charts.map(withLabel);
  const part = (s: string) => charts.filter((c) => sectionOf(c) === s);
  const block = (k: string, title: string, lede: string, body: ReactNode) => (
    <section key={k}>
      <h3 className="ds-h">{title}</h3>
      <p className="ds-note" style={{ marginTop: -6 }}>{lede}</p>
      {body}
    </section>
  );
  // every lens's reading is kept: the first is drawn on the chart, the others are listed under it by lens name
  const lensName = Object.fromEntries(topic.an.lenses.map((l) => [l.key, l.name]));
  const others = (c: (typeof charts)[number]) => Object.entries(c.lenses).filter(([k, l]) => k !== lensFor(c) && (l.reading || (l.pins ?? []).length))
    .map(([k, l]) => ({ name: lensName[k] ?? k, reading: l.reading, pins: l.pins }));
  const grid = (cs: typeof charts) => <div className="an-charts">{cs.map((c) => <ChartCard key={c.id} c={c} lensKey={lensFor(c)} others={others(c)} />)}</div>;
  return (
    <>
      <div className="an-tiles">
        {topic.an.headline.map((h) => <div className="an-tile" key={h.label}><span>{h.label}</span><b>{h.value}</b><small>{h.note}</small></div>)}
      </div>
      {block("report", "1. What the report says", "Figures as the company prints them, each chart linked to the pages it comes from.", grid(part("report")))}
      {block("outside", "2. Does outside data agree?", "Each disclosure set against a source that does not come from the company. Thresholds are on the Method page.",
        <>{part("outside").length > 0 && grid(part("outside"))}<div style={{ marginTop: 18 }}><CheckTable rows={checks} /></div></>)}
      {part("local").length > 0 && block("local", "3. What it means locally", "Where the company’s mines are and how much of each district’s work coal accounts for. Context, not a measure of the company.", grid(part("local")))}
    </>
  );
}

/** Seven boxes, one per stage: how much of it the company's own report shows. Each links to its stage below (or on the Transition tab). */
export function TransitionScore({ ticker, here }: { ticker: string; here?: boolean }) {
  const c = txFor(ticker); if (!c) return null;
  return (
    <div className="tx-score">
      {c.stages.map((s, i) => (
        <Link key={s.key} href={here ? `#${s.key}` : `/companies/${ticker.toLowerCase()}/transition/#${s.key}`} className={`tx-${s.status}`} scroll={!here ? undefined : false}>
          <b>{TX.stages[i].name}</b>{s.disclosed} of {s.of}
        </Link>
      ))}
    </div>
  );
}

/** The Transition tab: each stage asks one question; the company's own figures answer it, outside sources sit beside them. */
export function TransitionLadder({ ticker }: { ticker: string }) {
  const c = txFor(ticker); if (!c) return null;
  return (
    <>
      <h3 className="ds-h">Is it moving away from coal? Seven stages</h3>
      <p className="ds-note" style={{ marginTop: -6 }}>A company that is transitioning would say so, fund it, build it, hire for it, train for it and change where its people work, and the results would show. Each box counts what the company’s own report gives for that stage; <span className="an-label an-label-outside_estimate">Outside estimate</span> and <span className="an-label an-label-pending">Context</span> rows come from other sources and are never counted. Not disclosed means the report does not print it, not that it does not happen.</p>
      {c.kind === "utility" && <p className="ds-note">A state electricity utility, read on the same seven stages without the coal-mining questions (coal output, mine closure, mining provinces, mine methane, non-coal revenue). Its coal is in the power plants it owns, under Builds and Funds.</p>}
      <TransitionScore ticker={ticker} here />
      {c.stages.map((s, i) => (
        <section key={s.key} id={s.key}>
          <h3 className="ds-h">{i + 1}. {TX.stages[i].name}: {TX.stages[i].question.replace(/\?$/, "")}? <span className={`an-label tx-${s.status}`} style={{ verticalAlign: "middle" }}>{STATUS[s.status]}</span></h3>
          <div className="b-card">
            <ul className="tx-items">
              {s.items.map((it) => (
                <li key={it.id}>
                  <div>{it.name}{it.source === "derived" && <div><span className="an-label an-label-pending">Calculated</span></div>}{it.source === "outside" && <div><span className={`an-label ${it.id === "EXPOSURE" ? "an-label-pending" : "an-label-outside_estimate"}`}>{it.id === "EXPOSURE" ? "Context" : "Outside estimate"}</span></div>}</div>
                  <div>{it.disclosed ? <>
                    {it.series ? it.series.map((p) => `${p.year}: ${p.value}`).join(" · ") : it.value}{it.year && !it.series ? <span className="dim"> ({it.year})</span> : null}
                    {it.ref && <div className="dim">{it.ref}{it.checked ? " · checked against the page" : ""}</div>}
                  </> : <span className="dim">{it.held ?? "Not disclosed in the reports read"}</span>}</div>
                </li>
              ))}
            </ul>
          </div>
          {s.key === "results" && <SatelliteLand ticker={ticker} />}
        </section>
      ))}
      <p className="ds-note">How the stages are built and what each datapoint means: <Link href="/topics/transition/">Transition across companies</Link> and <Link href="/methodology/">Method</Link>.</p>
    </>
  );
}

const ha = (v?: number | null) => v == null ? "–" : `${Math.round(v).toLocaleString("en-US")} ha`;

/** Results, seen from space: pictures of each mine by dry season, what changed, and the satellite's hectares beside the report's. */
export function SatelliteLand({ ticker }: { ticker: string }) {
  const sites = satFor(ticker); if (!sites.length) return null;
  const rep = checksFor(ticker, "transition").filter((c) => c.check === "land_opened" || c.check === "land_greened");
  const keys = [...new Map(rep.map((c) => [`${(c as { group?: string }).group ?? ""}|${c.year}`, { g: (c as { group?: string }).group ?? "", y: c.year as number }])).values()]
    .sort((a, b) => a.g.localeCompare(b.g) || a.y - b.y);
  const grouped = keys.some((k) => k.g);
  const get = (k: string, g: string, y: number) => rep.find((c) => c.check === k && c.year === y && ((c as { group?: string }).group ?? "") === g);
  const anyMasked = sites.some(([, s]) => s.masked);
  const iso = isolatedShare(ticker, sites.map(([, x]) => x));
  return (
    <div className="b-card sat">
      <h4 className="ds-h" style={{ marginTop: 0 }}>Seen from space: land opened and land turned green <span className="an-label an-label-outside_estimate" style={{ verticalAlign: "middle" }}>Outside estimate</span></h4>
      <p className="ds-note">Each dry season (June to October) is one cloud-free picture built from every Sentinel-2 pass. Inside the outline, ground is read as bare or vegetated from how green it is; a cell that turns from vegetated to bare counts as opened, one that turns from bare to vegetated as greened. Replanted land takes one to three years to show, so the satellite trails the report. The outlines come from mapped mine footprints, which say where mining is but not whose it is: where mines sit close together an outline also takes in neighbours' pits. Each site is therefore marked isolated or crowded by how much of its outline lies nearer another mine GEM lists, and the satellite's hectares are set beside the company's own figures only when isolated sites carry nearly all of its output. {keys.length === 0 ? `Here they carry ${Math.round(iso * 100)}% of it, so the figures below describe the land around each mine, not the company's accounts.` : ""} {anyMasked
        ? "Land the 2021 oil-palm map shows as plantation is left out of newly green, so plantation replanting does not count as reclamation; it stays in newly bare, because mines also expand into old plantations."
        : "The outlines also take in oil-palm blocks and villages around the mines; plantation replanting reads as land opened and then greened, so newly green runs high. Treat newly bare as the closer measure."}</p>
      {keys.length > 0 && (
        <table className="data sat-table">
          <thead><tr>{grouped && <th>Unit</th>}<th>Year</th><th>Report: opened</th><th>Satellite: newly bare</th><th>Report: reclaimed</th><th>Satellite: newly green</th></tr></thead>
          <tbody>{keys.map(({ g, y }) => { const o = get("land_opened", g, y), r = get("land_greened", g, y); const x = (o ?? r) as unknown as { satBare?: number; satGreen?: number }; return (
            <tr key={`${g}${y}`}>{grouped && <td>{g}</td>}<td>{y}</td><td>{o ? ha(o.report as number) : <span className="dim">not printed</span>}</td><td>{ha(x.satBare)}</td><td>{r ? ha(r.report as number) : <span className="dim">not printed</span>}</td><td>{ha(x.satGreen)}</td></tr>); })}</tbody>
        </table>
      )}
      {sites.map(([id, s]) => {
        const ys = s.images.years; const a = ys[0], b = ys[ys.length - 1]; const name = s.mines.map((m) => m.name.replace(/ Coal Mine$/, "")).join(", ");
        return (
          <div key={id} className="sat-site">
            <h5>{name} <span className="dim">· {ha(s.areaHa)} watched · {s.crowded != null && s.crowded >= CROWDED ? `crowded: ${Math.round(s.crowded * 100)}% of the outline is nearer another mine` : "isolated"}</span></h5>
            <p>{s.reading}</p>
            {ys.length >= 2 && <div className="sat-grid">
              <figure><BeforeAfter before={`/satellite/${id}_${a}.png`} after={`/satellite/${id}_${b}.png`} a={String(a)} b={String(b)} alt={name} /><figcaption>Drag to compare the {a} and {b} dry seasons. White line: the outline watched.</figcaption></figure>
              {s.images.change && <figure><img className="sat-img" src={`/satellite/${s.images.change}`} alt={`${name}, change ${a} to ${b}`} /><figcaption><span className="sat-key" style={{ background: "#e63c32" }} /> opened since {a} · <span className="sat-key" style={{ background: "#3cc85a" }} /> turned green since {a}</figcaption></figure>}
              <figure><YearStrip site={id} years={ys} alt={name} /><figcaption>Each dry season.</figcaption></figure>
              {s.latest && <figure><img className="sat-img" src={`/satellite/${id}_latest.png`} alt={`${name}, latest clear picture`} /><figcaption>Latest picture, {typeof s.latest === "string" ? s.latest : `${s.latest.date}, ${Math.round(s.latest.clear * 100)}% of the outline clear`}. Refreshed monthly.</figcaption></figure>}
            </div>}
            <table className="data sat-table"><thead><tr><th>Dry season</th><th>Bare</th><th>Vegetated</th><th>Newly bare</th><th>Newly green</th><th>Measurable</th></tr></thead>
              <tbody>{Object.entries(s.years).filter(([, v]) => v.bareHa != null).map(([y, v]) => (
                <tr key={y}><td>{y}</td><td>{ha(v.bareHa)}</td><td>{ha(v.vegetatedHa)}</td><td>{ha(v.newlyBareHa)}</td><td>{ha(v.newlyGreenHa)}</td><td>{Math.round((v.clearShare ?? 0) * 100)}%</td></tr>))}</tbody></table>
            {(() => { const fl = FOREST.sites[id]; if (!fl) return null; return (s.crowded ?? 0) < CROWDED
              ? <p style={{ fontSize: 14 }}>Tree cover lost inside the outline, 2021–2025: {ha(fl.loss2021to2025Ha)} (of {ha(fl.forest2000Ha)} with tree cover in 2000). Any stand-replacing loss counts: mining, plantation clearing, fire, logging. <span className="dim">{FOREST.credit}.</span></p>
              : <p className="dim" style={{ fontSize: 12 }}>Tree cover loss not shown: the outline takes in neighbouring mines' land.</p>; })()}
            <p className="dim" style={{ fontSize: 12 }}>Outline: {s.outline}{s.fallback ? " (approximate)" : ""}.{s.masked ? ` Oil palm inside the outline (2021 map): ${ha(s.palmHa)}, left out of newly green.` : " Oil palm not masked at this site."}</p>
          </div>
        );
      })}
      <p className="dim" style={{ fontSize: 12 }}>{SAT.credit}. Sources: {SAT_SRC.map((x, i) => <span key={i}>{i ? "; " : ""}<a href={x.url}>{x.label}</a></span>)}. Bare below NDVI {SAT.method.bare}, vegetated from {SAT.method.veg}, {SAT.method.res} m cells. The outline says where to look; the land is attributed to the company through GEM's mine ownership, and outlines can include neighbouring operations.</p>
    </div>
  );
}
