import { TopBar } from "@/components/Chrome";
import { Link } from "next-view-transitions";
import CompanyDirectory from "@/components/CompanyDirectory";
import { loadCompanies } from "@/lib/companies";
import { DATASETS } from "@/lib/datasets";
import { allTickers } from "@/lib/companyPages";

export const revalidate = 300; // refresh from the database every 5 minutes
export const metadata = { title: "Companies — Sanara Intelligence" };

export default async function Companies() {
  const { inds, mxInds, rows } = await loadCompanies();
  const first = rows.find((r) => r.state === "reviewed") ?? rows[0];
  const initial = Math.max(0, first ? first.cells.findIndex((c) => c.status === "disclosed" && /\d/.test(c.value)) : 0);
  const withData = rows.filter((r) => r.state === "reviewed" || r.state === "machine").length;
  return (
    <>
      <TopBar active="Companies" />
      <section className="b-dark b-head">
        <div className="in">
          <div className="lead rise">
            <div className="b-crumb">Dataset: {DATASETS[0].name}</div>
            <h2 style={{ marginTop: 8 }}>Indonesian public <span className="b-em" style={{ color: "var(--lime)" }}>companies</span></h2>
            <p className="b-lede">Filter by name or industry, then open a company or compare them datapoint by datapoint.</p>
          </div>
          <div className="b-headmeta rise" style={{ ["--d" as any]: "120ms" }}>
            <b>{withData}</b> companies with data<br /><b>{inds.length}</b> datapoints per company
          </div>
        </div>
      </section>
      <section className="b-sec b-inner wide">
        {rows.length > 0 ? <CompanyDirectory rows={rows} inds={mxInds} initial={initial} pages={allTickers()} /> : <div className="b-card">No companies are loaded yet.</div>}
      </section>
      <div className="b-foot">
        <div>Counts of disclosed datapoints, not a rating. Based on published reports; companies were not consulted.</div>
        <div><Link href="/datasets/">Datasets</Link> · <Link href="/methodology/">Method</Link> · <Link href="/ask/">Sanara.AI</Link></div>
      </div>
    </>
  );
}
