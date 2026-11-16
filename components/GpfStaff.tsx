import staff from "@/lib/gpf/staff.json";
import pub from "@/lib/gpf/public.json";
import { GpfRun, RUN_TICKERS } from "@/components/GpfRun";

const T = ({ head, rows, num = [] as number[], wide = [] as number[] }: { head: string[]; rows: (string | null)[][]; num?: number[]; wide?: number[] }) => (
  <div className="gp-scroll">
    <table className="data gp-t">
      <thead><tr>{head.map((h, i) => <th key={i} className={num.includes(i) ? "num" : undefined}>{h}</th>)}</tr></thead>
      <tbody>
        {rows.map((r, j) => (
          <tr key={j}>{r.map((c, i) => <td key={i} className={num.includes(i) ? "num" : wide.includes(i) ? "w" : undefined}>{c}</td>)}</tr>
        ))}
      </tbody>
    </table>
  </div>
);

/** Staff view of the Green Project Financing pilot. Everything here is unreviewed working material. */
export function GpfStaff({ company }: { company?: string }) {
  const tickers = RUN_TICKERS;
  const ticker = company && tickers.includes(company.toUpperCase()) ? company.toUpperCase() : pub.pilot.ticker;
  const pilot = ticker === pub.pilot.ticker;          // the scoping sections below the run belong to the pilot company only
  const [main, impact, press] = staff.tables;
  // the workbook spells out the source of every row; the table needs only how it was read
  const how = (t: string) => (t.startsWith("2023 to 2025") ? "Checked; 2022 web" : /local file/.test(t) ? "Checked" : t.startsWith("Press") ? "Press" : /web reading/.test(t) ? "Web reading" : t);
  const short = (rows: string[][]) => rows.map((r) => r.map((c, i) => (i === r.length - 1 ? how(c) : c)));
  const dps = pub.blocks.flatMap((b) => b.datapoints.map((d) => ({ ...d, block: b.letter, ...(staff.datapoints as Record<string, { seenAt: string | null; value: string | null; decision: string | null; comment: string | null }>)[d.id] })));
  return (
    <>
      <div className="pagehead">
        <div>
          <div className="kicker">Admin / Dataset pilot</div>
          <h1>Green Project Financing</h1>
          <p className="lede">{pilot ? `Pilot company ${pub.pilot.name}` : `Company ${ticker}`} · definitions v{staff.version} · updated {staff.updated}</p>
        </div>
        <div className="meta"><a href="/admin/datasets/green-project-financing/progress/">Progress and definitions</a></div>
      </div>
      <p className="gp-warn"><b>Not reviewed.</b> Working material: the extraction run and the hand-read scoping figures it is scored against. Figures marked “web reading” have not been checked against the page of the file. Nothing here is on the public site, and none of it should be quoted.</p>
      <nav className="gp-toc">{(pilot ? ["Run", "Decisions", "Figures", "Checks", "Allocation", "Findings", "External", "Instruments", "Datapoints"] : ["Run"]).map((s) => <a key={s} href={`#${s.toLowerCase()}`}>{s}</a>)}</nav>

      {tickers.length > 1 && (
        <nav className="an-switch" aria-label="Company">
          {tickers.map((t) => <a key={t} href={`?c=${t}`} className={t === ticker ? "active" : undefined}>{t}</a>)}
        </nav>
      )}

      <GpfRun ticker={ticker} />

      {pilot && <>

      <div className="section" id="decisions">
        <h2>Decisions</h2>
        <T head={["No.", "Decision", "Outcome", "Status"]} rows={staff.decisions.map((d) => [d.no, d.decision, d.outcome, d.status])} wide={[1, 2]} />
      </div>

      <div className="section" id="figures">
        <h2>Hand-read figures (the answer key)</h2>
        <p className="note">Typed from the sources with the unit as printed. Blank means not printed in the sources read. Pages are those of the Sustainability Report 2025 unless prefixed AR. “Checked” means matched to the page of the file; “web reading” means read as text and not yet matched.</p>
        <T head={[...main.head.slice(0, 10), "How read"]} rows={short(main.rows)} num={[3, 4, 5, 6, 7]} wide={[1, 9]} />
        <h3 className="gp-h3">Bond impact figures</h3>
        <T head={impact.head.map((h, i) => (i >= 5 && i <= 7 ? "" : h)).filter((_, i) => i < 5 || i > 7)} rows={short(impact.rows).map((r) => r.filter((_, i) => i < 5 || i > 7))} num={[3, 4]} wide={[1, 2, 6]} />
        <h3 className="gp-h3">Earlier years and context: press only</h3>
        <T head={press.head.filter((_, i) => i < 5 || i > 7)} rows={press.rows.map((r) => r.filter((_, i) => i < 5 || i > 7))} num={[3, 4]} wide={[1, 6, 7]} />
      </div>

      <div className="section" id="checks">
        <h2>Checks on the hand-read figures</h2>
        <p className="note">Calculated in the workbook from the figures above.</p>
        <T head={["Check", "What it tests", "2025", "2024", "2023", "2022", "Reading"]} rows={staff.checks} num={[2, 3, 4, 5]} wide={[1, 6]} />
        <h3 className="gp-h3">Avoided emissions in the bond reports</h3>
        <T head={["", "", "", "", "Reading"]} rows={staff.checksExtra.map((r) => [r[0], r[1], r[2], r[3], r[6]])} num={[2, 3]} wide={[1, 4]} />
      </div>

      <div className="section" id="allocation">
        <h2>Bond allocation history</h2>
        <p className="note">One snapshot per report. A later snapshot does not replace an earlier one.</p>
        {staff.allocation.map((s, i) => (
          <div className="gp-snap" key={i}>
            <h3 className="gp-h3">{s.instrument} · as of {s.asOf}</h3>
            <p className="note">{s.source} · {s.how} · rows add to {s.sum} against a printed total of {s.printed} ({s.unit})</p>
            <T head={["Category", "Financed or refinanced (loan years)", `Amount, ${s.unit}`, "Share printed"]} rows={s.lines.map((l) => [l.category, l.basis, l.amount, l.share])} num={[2, 3]} wide={[0, 1]} />
            {s.note && <p className="gp-snapnote">{s.note}</p>}
          </div>
        ))}
      </div>

      <div className="section" id="findings">
        <h2>Findings</h2>
        <T head={["No.", "What the reports show", "Pages", "What it means for the dataset"]} rows={staff.findings.map((f) => [f.no, f.what, f.pages, f.meaning])} wide={[1, 3]} />
      </div>

      <div className="section" id="external">
        <h2>External checks: found so far</h2>
        <T head={["ID", "Question", "Why it matters here", "Found so far"]} rows={staff.dueDiligence.map((d) => [d.id, d.question, d.why, d.found])} wide={[1, 2, 3]} />
        <h3 className="gp-h3">Press sources used</h3>
        <ul className="gp-press">{staff.press.map((p) => <li key={p.url}><a href={p.url} target="_blank" rel="noopener noreferrer">{p.title}</a> <span>{p.publisher} · {p.use}</span></li>)}</ul>
      </div>

      <div className="section" id="instruments">
        <h2>Instrument records</h2>
        <T head={["Field", "Sustainability Bond USD 2021", "ESG Repo 2022", "Green Bond I Phase I 2023", "Green Bond I Phase II 2025", "Sustainability Bond IDR 2025"]} rows={staff.instrumentExamples.slice(1).map((e) => [e.field, ...e.values])} wide={[1, 2, 3, 4, 5]} />
      </div>

      <div className="section" id="datapoints">
        <h2>Datapoints: where each was seen</h2>
        <T head={["ID", "Datapoint", "Status", "Seen at", "Value seen for 2025 (as printed)", "Decision"]} rows={dps.map((d) => [d.id, d.name, d.status, d.seenAt, d.value, d.decision ?? d.comment])} wide={[1, 3, 4]} />
      </div>
      </>}
    </>
  );
}
