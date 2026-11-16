import { Page } from "@/components/Chrome";
import { currentUser } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

const AREAS = [
  ["Green Project Financing pilot", "/admin/datasets/green-project-financing/", "Pilot figures, checks, bond allocation history and findings for the dataset in development", "open"],
  ["Green Project Financing: progress and definitions", "/admin/datasets/green-project-financing/progress/", "Pilot stages, the 58 datapoint definitions and the status of each source document", "open"],
  ["Review queue", "/admin/review", "Approve, correct or reject extracted rows beside the source page", "step 3"],
  ["Extraction runs", "/admin/runs", "Run status, agreement rates, token cost; start a run for a document", "step 6"],
  ["Taxonomy", "/admin/taxonomy", "Upload the indicator workbook, see the gold-set delta, activate a version", "step 6"],
  ["Documents", "/admin/documents", "Upload issuer reports; ingest runs in the pipeline", "step 6"],
];

export default async function Admin() {
  const user = await currentUser();
  return (
    <Page active="Admin">
      <div className="pagehead">
        <div>
          <div className="kicker">Admin</div>
          <h1>Workbench</h1>
          <p className="lede">Signed in as <span className="mono">{user?.email}</span> · role <span className="tier NR">{user?.role}</span></p>
        </div>
      </div>
      <div className="section">
        <table className="data">
          <thead><tr><th>Area</th><th>Path</th><th>What it does</th><th>Status</th></tr></thead>
          <tbody>
            {AREAS.map(([name, path, what, status]) => (
              <tr key={path}>
                <td>{name}</td><td className="mono" style={{ fontSize: 13 }}>{status === "open" ? <a href={path}>{path}</a> : path}</td>
                <td style={{ fontSize: 14, color: "var(--ink-2)" }}>{what}</td>
                <td><span className="tag">{status}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Page>
  );
}
