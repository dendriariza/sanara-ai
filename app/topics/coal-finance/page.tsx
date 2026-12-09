import { Link } from "next-view-transitions";
import { BrandPage } from "@/components/Chrome";
import { ChartCard } from "@/components/AnalysisCharts";
import { FIN_SRC, POWER, chart } from "@/lib/power";
import { allTickers } from "@/lib/companyPages";
import policies from "@/taxonomy/green-financing/coal_policies.json";

const POL = (policies as unknown as { banks: Record<string, { ticker: string; report: string; kind: string; says: string }> }).banks;
const KIND: Record<string, string> = { conditions: "Finances coal subject to conditions", exit: "Says it stopped financing coal plants", none_found: "No coal policy found" };

export const metadata = { title: "Who finances coal power — Topics — Sanara Intelligence" };

// GEM financier names -> the bank pages on this site, where the bank's own green-finance disclosure is read
const TICKER: Record<string, string> = { "Bank Mandiri": "BMRI", "Bank Negara Indonesia (BNI)": "BBNI", "Bank Rakyat Indonesia (BRI)": "BBRI", "Bank Central Asia (BCA)": "BBCA",
  "Bank Permata": "BNLI", "Bank Tabungan Negara": "BBTN", "Bank Mega": "MEGA", "OCBC NISP": "NISP", "Bank Jatim": "BJTM", "Bank Bukopin": "BBKP",
  "PT Bank Pembangunan Daerah Jawa Barat dan Banten (Bank BJB)": "BJBR" };
const usd = (v: number) => (v >= 1e9 ? `USD ${(v / 1e9).toFixed(2)} bn` : `USD ${Math.round(v / 1e6).toLocaleString("en-US")} m`);

/** Lenders and equity investors in Indonesian coal power, from Global Energy Monitor; every bank shown the same way. */
export default function CoalFinance() {
  const f = POWER.finance, pages = new Set(allTickers());
  const top = f.byCountry.filter((c) => c.country !== "Unknown").slice(0, 6);
  const lab = (c: string) => ({ "United Kingdom": "UK", "South Korea": "Korea", "United States": "US" } as Record<string, string>)[c] ?? c;
  const charts = [
    chart("by-country", "Coal-plant finance deals by the financier's country", "bars", "Deals", top.map((c) => lab(c.country)),
      [{ key: "all", label: "All years", values: top.map((c) => c.deals) }, { key: "new", label: "Closed 2021 or later", values: top.map((c) => c.since2021) }],
      "One deal = one financier, one plant, one year, one type of finance (loan, refinancing or equity). GEM repeats a deal for each unit of a plant; repeats are counted once.", FIN_SRC,
      `Since 2021, Indonesian financiers account for ${f.byCountry.find((c) => c.country === "Indonesia")?.since2021 ?? 0} deals, more than any other country.`,
      `${f.unknownFinancier} of ${f.deals} deals have a financier or financier country GEM could not identify; they are not shown.`),
  ];
  return (
    <BrandPage active="Topics" wide kicker={<><Link href="/topics/">Topics</Link> / Coal and mining</>}
      title={<>Who <span className="b-em" style={{ color: "var(--lime)" }}>finances</span> coal power</>}
      lede="Loans and equity behind Indonesia's coal plants, and which Indonesian banks appear in the record, set beside the green-finance disclosure each bank publishes."
      meta={<>Global Energy Monitor<br /><b>Outside estimate</b></>}>
      <nav className="an-switch" aria-label="Topic sections"><a href="#charts">By country</a><a href="#banks">Indonesian banks</a><a href="#reading">How to read it</a></nav>
      <section id="charts"><div className="an-charts">{charts.map((c) => <ChartCard key={c.id} c={c} lensKey="all" />)}</div></section>
      <section id="banks">
        <h3 className="ds-h">Indonesian banks financing coal plants</h3>
        <p className="ds-note" style={{ marginTop: -6 }}>Every Indonesian bank in GEM’s record, ordered by number of deals and shown the same way. Amounts are the financier’s own part of each deal where GEM gives one; many are undisclosed. Captive = a plant powering a smelter or industrial park. Open a bank for its deals; where the bank has a page here, its own green-finance disclosure is one click away.</p>
        <div className="b-card" style={{ overflowX: "auto" }}><table className="data">
          <thead><tr><th>Bank</th><th className="num">Plants</th><th className="num">Deals</th><th className="num">Known amount</th><th className="num">Amount undisclosed</th><th className="num">Closed 2021 or later</th><th className="num">Captive plants</th></tr></thead>
          <tbody>{f.banks.map((b) => (
            <tr key={b.name}>
              <td><details><summary>{b.name}{POL[b.name] && <div className="dim">{KIND[POL[b.name].kind]}</div>}</summary>
                {POL[b.name] && <p style={{ margin: "8px 0 0" }}><b>Its own report:</b> {POL[b.name].says} <span className="dim">({POL[b.name].ticker} {POL[b.name].report})</span></p>}
                <ul className="tx-items" style={{ marginTop: 8 }}>{b.deals.map((d, i) => <li key={i}><div>{d.plant}<div className="dim">{d.owner}</div></div><div>{d.year ?? "Year unknown"} · {d.type}{d.usd ? ` · ${usd(d.usd)}` : ""}{d.captive ? ` · captive (${d.captive})` : ""} · plant {d.plantStatus}</div></li>)}</ul>
                {TICKER[b.name] && pages.has(TICKER[b.name]) && <p className="dim" style={{ margin: "6px 0 0" }}><Link href={`/companies/${TICKER[b.name].toLowerCase()}/`}>{TICKER[b.name]}: its own disclosure</Link></p>}
              </details></td>
              <td className="num">{b.plants}</td><td className="num">{b.dealCount}</td><td className="num">{b.knownUsd ? usd(b.knownUsd) : "–"}</td><td className="num">{b.unknownAmount}</td><td className="num">{b.since2021}</td><td className="num">{b.captive}</td>
            </tr>
          ))}</tbody>
        </table></div>
      </section>
      <section id="reading">
        <h3 className="ds-h">How to read it</h3>
        <div className="b-card"><ul className="tx-items">
          <li><div><b>A floor, not a total</b></div><div>GEM records finance it can find in public sources. Many deals have an unidentified financier or no amount, and lending to coal miners (rather than plants) is not covered, so each bank’s real coal exposure is at least this and probably more.</div></li>
          <li><div><b>Policy beside record</b></div><div>Where a bank’s own report states a coal policy, it is quoted in paraphrase with its page, under the bank’s name. A policy that sets conditions is not contradicted by new deals; a stated exit followed by new deals is.</div></li>
          <li><div><b>Same rule for every bank</b></div><div>All banks come from the same dataset and are shown the same way, with no ranking beyond the number of deals. No bank is singled out.</div></li>
          <li><div><b>Closed deals</b></div><div>A deal closed years ago may have been repaid; GEM marks repayment where known. The year column shows when each was closed.</div></li>
          <li><div><b>The plants</b></div><div>Who owns them and how much of new coal is captive: <Link href="/topics/coal-power/">Coal power in Indonesia</Link>.</div></li>
        </ul></div>
      </section>
    </BrandPage>
  );
}
