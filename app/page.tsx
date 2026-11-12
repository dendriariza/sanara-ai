import { Link } from "next-view-transitions";
import { TopBar } from "@/components/Chrome";
import CountUp from "@/components/CountUp";
import CompanySearch from "@/components/CompanySearch";
import { loadCompanies } from "@/lib/companies";
import { DATASETS } from "@/lib/datasets";

export const revalidate = 300; // refresh from the database every 5 minutes

export default async function Home() {
  const { inds, mxInds, rows } = await loadCompanies();
  const withData = rows.filter((r) => r.state === "reviewed" || r.state === "machine");
  const reviewed = rows.filter((r) => r.state === "reviewed");
  const industries = [...new Set(withData.map((r) => r.industry))];
  const top = reviewed[0] ?? withData[0];
  const samples = top
    ? top.cells.map((c, i) => ({ c, i })).filter(({ c }) => (c.status === "disclosed" || c.status === "machine") && /\d/.test(c.value) && c.value.length <= 22).slice(0, 3)
        .map(({ c, i }) => ({ id: mxInds[i].id, label: mxInds[i].label, value: c.value, page: (c.note.match(/page (\d+)/) ?? [])[1] ? `p. ${(c.note.match(/page (\d+)/) ?? [])[1]}` : "" }))
    : [];
  const items = withData.map((r) => ({ ticker: r.ticker, name: r.name, industry: r.industry, search: r.search }));

  return (
    <>
      <TopBar active="Home" />
      <section className="b-hero has-photo">
        <div className="ph" aria-hidden />
        <div className="in">
          <div className="copy">
            <div className="b-eyebrow rise">Sanara Intelligence</div>
            <h1 className="rise" style={{ ["--d" as any]: "80ms" }}>Sustainability disclosure data on Indonesian public <span className="b-em">companies</span></h1>
            <p className="rise" style={{ ["--d" as any]: "180ms" }}>What listed companies publish about their workforce and the green transition. Every figure is sourced to a report page.</p>
            <div className="rise" style={{ ["--d" as any]: "260ms" }}><CompanySearch items={items} /></div>
            <div className="b-cta rise" style={{ ["--d" as any]: "320ms" }}>
              <Link href="/companies/" className="b-pill lime">Browse companies</Link>
              <Link href="/ask/" className="b-pill ghost">Ask Sanara.AI</Link>
            </div>
          </div>
          {top && (
            <Link href={`/issuers/${top.ticker}/`} className="hero-panel rise" style={{ ["--d" as any]: "400ms" }}>
              <div className="hp-top"><span className="tk">{top.ticker}</span><span>{top.name}</span></div>
              <div className="hp-n">{top.disclosed}<small> of {top.total} {top.state === "reviewed" ? "disclosed" : "found"}</small></div>
              <div className="hp-strip" aria-hidden>
                {top.cells.map((c, i) => <i key={i} className={`s-${c.status}`} style={{ ["--i" as any]: i }} />)}
              </div>
              {samples.map((x) => (
                <div className="hp-row" key={x.id}>
                  <div className="l">{x.label}</div>
                  <div className="v">{x.value}<span>{x.page}</span></div>
                </div>
              ))}
              <div className="hp-more">View all datapoints <span aria-hidden>→</span></div>
            </Link>
          )}
        </div>
      </section>

      <section className="b-stats">
        <div className="in" data-reveal="stagger">
          <div className="b-stat"><div className="n"><CountUp to={withData.length} /></div><div className="l">{withData.length === 1 ? "company" : "companies"} covered</div></div>
          <div className="b-stat"><div className="n"><CountUp to={industries.length} /></div><div className="l">{industries.length === 1 ? "industry" : "industries"}</div></div>
          <div className="b-stat"><div className="n"><CountUp to={inds.length} /></div><div className="l">datapoints per company</div></div>
          <div className="b-stat"><div className="n"><CountUp to={reviewed.length} /></div><div className="l">reviewed by an analyst so far</div></div>
        </div>
      </section>

      <section className="b-sec">
        <div data-reveal>
          <h2>What you can <span className="b-em">do here</span></h2>
          <p className="b-sub">Three ways into the same data.</p>
        </div>
        <div className="h-cards" data-reveal="stagger">
          <Link className="h-card" href="/companies/">
            <div className="k">Companies</div>
            <h3>Look up or compare companies</h3>
            <p>Filter by name or industry. Open a company for every datapoint with its page and quote, or compare several side by side.</p>
            <div className="more">Browse companies <span aria-hidden>→</span></div>
          </Link>
          <Link className="h-card" href="/datasets/">
            <div className="k">Datasets</div>
            <h3>See what is collected</h3>
            <p>{DATASETS[0].name}: {inds.length} datapoints, each with a definition and a rule for what counts as disclosed.</p>
            <div className="more">View datasets <span aria-hidden>→</span></div>
          </Link>
          <Link className="h-card" href="/ask/">
            <div className="k">Sanara.AI</div>
            <h3>Ask a question</h3>
            <p>Each answer cites the report page it came from and says when a figure has not been reviewed yet.</p>
            <div className="more">Open Sanara.AI <span aria-hidden>→</span></div>
          </Link>
        </div>
      </section>

      <section className="b-sec" style={{ paddingTop: 0 }}>
        <div data-reveal>
          <h2>How the data is <span className="b-em">made</span></h2>
        </div>
        <ol className="h-steps" data-reveal="stagger">
          <li><i>1</i><h3>Collect</h3><p>We take the company's own published sustainability or annual report.</p></li>
          <li><i>2</i><h3>Extract</h3><p>Each datapoint is read from the report with its page and quote. Automatic checks confirm the quote and the figure are on that page.</p></li>
          <li><i>3</i><h3>Review</h3><p>An analyst approves, corrects or rejects each figure. Until then it is shown as Not reviewed.</p></li>
        </ol>
        <p className="h-note" data-reveal>We count what is disclosed. We do not score or rate companies. <Link href="/methodology/">Method</Link></p>
      </section>

      <section className="b-dark">
        <div className="in h-about">
          <div className="lead" data-reveal>
            <div className="b-crumb">Who we are</div>
            <h2 style={{ marginTop: 8 }}>A project of SANARA <span className="b-em" style={{ color: "var(--lime)" }}>Indonesia</span></h2>
            <p>
              SANARA Indonesia (Sustainability Network of Nusantara) is a home for young professionals who want to take part in
              sustainability efforts in real and practical ways. It connects sustainability-focused capital, expertise and ambition,
              with Indonesia as its main market. It is based in New York.
            </p>
            <div className="b-cta">
              <a href="https://www.sanaraindonesia.com/" target="_blank" rel="noopener noreferrer" className="b-pill lime">sanaraindonesia.com</a>
              <a href="mailto:info@sanaraindonesia.com" className="b-pill ghost">info@sanaraindonesia.com</a>
            </div>
          </div>
          <div className="pillars" data-reveal="stagger">
            {["Community Activation", "Public Awareness", "Policy Decisions", "Corporate Engagement"].map((p, k) => (
              <div key={p}><i>{k + 1}</i>{p}</div>
            ))}
          </div>
        </div>
      </section>

      <div className="b-foot">
        <div>Counts of disclosed datapoints, not a rating. Based on published reports; companies were not consulted. Not investment advice.</div>
        <div>
          <a href="https://www.linkedin.com/company/sanara-indonesia" target="_blank" rel="noopener noreferrer">LinkedIn</a> · <a href="https://www.instagram.com/sanara.indonesia" target="_blank" rel="noopener noreferrer">Instagram</a> · SANARA Indonesia, New York · Photo: Pexels
        </div>
      </div>
    </>
  );
}
