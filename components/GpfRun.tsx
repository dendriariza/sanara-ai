import runFile from "@/lib/gpf/run.json";

type Cell = { state: "ok" | "held"; dash?: boolean; value?: string; unit?: string; ref?: string; kind?: string; label?: string; flags?: string[]; others?: string[]; refs?: string[]; why?: string[]; tried?: string[] };
type Stmt = { state: "ok" | "held"; answer?: string; quote?: string; ref?: string; why?: string[]; conflict?: boolean; more?: { answer: string; quote: string; ref: string }[] } | null;
type Row = { id: string; name: string; unit: string; type: string; years?: Record<string, Cell>; statement?: Stmt };
type RunFile = {
  run: null | { combined: string; docs: number; cost: number; pagesRead: number; pagesChosen: number; model: string; prompt: string; definitions: string; status: string };
  runs: { id: string; doc: string; label: string; fy: number; type: string; model: string; finished: string; pagesChosen: number; pagesRead: number; pagesFailed: number[]; cost: number; budget: number; status: string }[];
  totals: { cells: number; agree: number; differ: number; one: number; notOnPage: number; yearCheckFailed: number; primary: number; held: number; datapointsWithValue: number };
  score: { hit: number; not_chosen: number; held: number; wrong: number; missing: number; total: number; items: { id: string; year: number; status: string; key: string; run: string }[] };
  scoreAllocations: { snapshot: string; found: boolean }[];
  years: string[];
  blocks: { letter: string; name: string; rows: Row[] }[];
  instruments: { key: string; name: string; identified?: boolean; fields: { field: string; value: string | null; refs: string[]; others: string[]; held: boolean }[]; impacts: { project: string; indicator: string; value: string; unit: string; ref: string }[] }[];
  allocations: { name: string; asOf: string; unit: string; total: number | null; refs: string[]; lines: { category: string; basis: string; amount: number; share: number | null }[] }[];
  checks: { id: string; name: string; year: number | null; ok: boolean | null; result?: string; detail: string }[];
  unmapped: { ref: string; table: string; label: string }[];
};
const ALL = runFile as unknown as Record<string, RunFile>;
export const RUN_TICKERS = Object.keys(ALL);
const STATUS: Record<string, string> = { not_chosen: "Printed, another value chosen", held: "Read but held back", wrong: "Different value", missing: "Not read" };
const n = (x: number) => x.toLocaleString("en-US");
const same = (a: string, b: string) => a.replace(/[^a-z0-9%]/gi, "").toLowerCase() === b.replace(/[^a-z0-9%]/gi, "").toLowerCase();

function Fig({ c, unit }: { c?: Cell; unit: string }) {
  if (!c) return <td className="num gp-c none">·</td>;
  if (c.state === "held") return <td className="num gp-c held" title={`Tried: ${(c.tried ?? []).join("; ")}`}><span>held</span><small>{(c.why ?? []).join("; ")}</small></td>;
  const flagged = (c.flags ?? []).length > 0;
  // the printed unit is shown only when it is not the datapoint's own: "IDR million" under an "IDR billion" datapoint, not "%" under "% of total loans"
  const u = c.unit && !same(c.unit, unit) && !(c.unit.includes("%") && unit.includes("%")) && !/[a-z%]/i.test(c.value ?? "") ? c.unit : "";
  return (
    <td className={`num gp-c ok${flagged ? " flag" : ""}`} title={[c.label, ...(c.others ?? []).map((o) => `also ${o}`)].filter(Boolean).join(" · ")}>
      <span>{c.value}</span>
      <small>{[u, c.ref, c.dash ? "dash" : "", ...(c.flags ?? [])].filter(Boolean).join(" · ")}</small>
    </td>
  );
}

/** Results of the latest pilot run, as committed by the run itself. Unreviewed. */
export function GpfRun({ ticker }: { ticker: string }) {
  const data = ALL[ticker];
  const r = data?.run;
  if (!r) return (
    <div className="section" id="run">
      <h2>Extraction run</h2>
      <p className="note">No run has finished yet. When one does, its results appear here: the score against the hand-read figures, the grid by block and year, bonds and checks.</p>
    </div>
  );
  const s = data.score, t = data.totals;
  const failed = data.checks.filter((c) => c.ok === false);
  return (
    <div className="section" id="run">
      <h2>Extraction run</h2>
      <p className="note">{r.docs} documents · {r.pagesRead} of {r.pagesChosen} chosen pages read · {r.model} · ${r.cost.toFixed(2)} in total · {r.status} · combined {r.combined.replace("T", " ").replace("Z", " UTC")}</p>
      <div className="gp-scroll"><table className="data gp-t">
        <thead><tr><th>Document</th><th className="num">Pages read</th><th className="num">Cost</th><th>Status</th><th>Run</th></tr></thead>
        <tbody>{data.runs.map((x) => <tr key={x.id}><td>{x.label}</td><td className="num">{x.pagesRead} of {x.pagesChosen}{x.pagesFailed.length ? ` (${x.pagesFailed.length} failed)` : ""}</td><td className="num">${x.cost.toFixed(2)}</td><td>{x.status}</td><td className="dim">{x.id}</td></tr>)}</tbody>
      </table></div>
      <dl className="gp-score">
        {s.total > 0
          ? <div className="big"><dt>Hand-read figures matched</dt><dd>{s.hit}<small> of {s.total}</small></dd></div>
          : <div className="big"><dt>Hand-read figures matched</dt><dd>—<small> none hand-read for this company</small></dd></div>}
        <div><dt>Printed, another value chosen</dt><dd>{s.not_chosen}</dd></div>
        <div><dt>Read but held back</dt><dd>{s.held}</dd></div>
        <div><dt>Different value</dt><dd className={s.wrong ? "bad" : undefined}>{s.wrong}</dd></div>
        <div><dt>Not read</dt><dd>{s.missing}</dd></div>
        <div><dt>Cells where the two readings agree</dt><dd>{n(t.agree)}<small> of {n(t.cells)}</small></dd></div>
        <div><dt>Checks failed</dt><dd>{failed.length}<small> of {data.checks.filter((c) => c.ok !== null).length}</small></dd></div>
      </dl>
      <p className="note">Each page is read twice, once from its text and once from its image. A figure is shown only where the two readings agree, the figure is found on the page text, and its column position does not contradict the year. Everything else is held. Where reports disagree about a year, the later report is primary and the earlier figure is listed as restated. The score covers the 2023 to 2025 figures typed by hand from the 2025 report. Held figures: {t.held}. Figures not found on the page text: {t.notOnPage}. Column position against the year failed: {t.yearCheckFailed}.</p>

      {s.items.length > 0 && (
        <details className="gp-fold">
          <summary>Hand-read figures the run did not match ({s.items.length})</summary>
          <div className="gp-scroll"><table className="data gp-t">
            <thead><tr><th>Datapoint</th><th>Year</th><th>Result</th><th>Hand-read</th><th>Run</th></tr></thead>
            <tbody>{s.items.map((i, k) => <tr key={k}><td className="tk">{i.id}</td><td>{i.year}</td><td>{STATUS[i.status] ?? i.status}</td><td>{i.key}</td><td>{i.run}</td></tr>)}</tbody>
          </table></div>
        </details>
      )}

      {data.blocks.map((b) => (
        <div key={b.letter}>
          <h3 className="gp-h3">{b.letter}. {b.name}</h3>
          <div className="gp-scroll"><table className="data gp-t gp-grid">
            <thead><tr><th>ID</th><th>Datapoint</th><th>Unit</th>{data.years.map((y) => <th className="num" key={y}>{y}</th>)}</tr></thead>
            <tbody>
              {b.rows.map((row) => row.years ? (
                <tr key={row.id}>
                  <td className="tk">{row.id}</td><td className="w">{row.name}</td><td>{row.unit}</td>
                  {data.years.map((y) => <Fig key={y} c={row.years![y]} unit={row.unit} />)}
                </tr>
              ) : (
                <tr key={row.id}>
                  <td className="tk">{row.id}</td><td className="w">{row.name}</td><td>{row.type}</td>
                  <td colSpan={data.years.length} className="gp-st">
                    {!row.statement ? <span className="dim">not read</span>
                      : row.statement.state === "held" ? <span className="dim">held: {(row.statement.why ?? []).join("; ")}</span>
                      : <><b>{row.statement.answer}</b>{row.statement.quote && <q>{row.statement.quote}</q>}<small>{row.statement.ref}</small>
                          {row.statement.conflict && <em className="gp-flag">other pages give a different answer</em>}
                          {(row.statement.more ?? []).map((m, k) => <div className="gp-more" key={k}><b>{m.answer}</b><small>{m.ref}</small></div>)}</>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </div>
      ))}

      <h3 className="gp-h3">Checks run in code</h3>
      <div className="gp-scroll"><table className="data gp-t">
        <thead><tr><th>Check</th><th>Year</th><th>Result</th><th>Detail</th></tr></thead>
        <tbody>{data.checks.map((c, k) => (
          <tr key={k}><td className="w">{c.name}</td><td>{c.year ?? ""}</td><td>{c.result ? c.result : c.ok === null ? "Not run" : c.ok ? "Passed" : <b className="gp-bad">Failed</b>}</td><td className="w">{c.detail}</td></tr>
        ))}</tbody>
      </table></div>

      <h3 className="gp-h3">Bonds and other labelled funding</h3>
      {data.instruments.length === 0 && <p className="note">None read.</p>}
      {data.instruments.filter((i) => i.identified).map((i) => (
        <details className="gp-fold" key={i.key}>
          <summary>{i.name} · {i.fields.filter((f) => !f.held).length} fields{i.impacts.length ? ` · ${i.impacts.length} impact figures` : ""}</summary>
          <div className="gp-scroll"><table className="data gp-t">
            <thead><tr><th>Field</th><th>Value</th><th>Sources</th><th>Also printed</th></tr></thead>
            <tbody>
              {i.fields.map((f) => <tr key={f.field}><td>{f.field}</td><td className="w">{f.held ? <span className="dim">held: readings differ</span> : f.value}</td><td className="w">{f.refs.join("; ")}</td><td className="w">{f.others.join("; ")}</td></tr>)}
              {i.impacts.map((m, k) => <tr key={`m${k}`}><td>impact</td><td className="w">{[m.project, m.indicator].filter(Boolean).join(": ")} — {m.value} {m.unit}</td><td>{m.ref}</td><td /></tr>)}
            </tbody>
          </table></div>
        </details>
      ))}
      {data.instruments.some((i) => !i.identified) && (
        <details className="gp-fold">
          <summary>Bond facts the run could not tie to one instrument ({data.instruments.filter((i) => !i.identified).reduce((x, i) => x + i.fields.length + i.impacts.length, 0)})</summary>
          <p className="note">Pages that name a bond only as “the Green Bond” or “the ESG Repo”, without year or currency. Kept for review, not attached to a record.</p>
          <ul className="gp-press">{data.instruments.filter((i) => !i.identified).flatMap((i) => [
            ...i.fields.filter((f) => !f.held).map((f, k) => <li key={`${i.key}f${k}`}>{i.name} · {f.field}: {f.value} <span>{f.refs.join("; ")}</span></li>),
            ...i.impacts.map((m, k) => <li key={`${i.key}m${k}`}>{i.name} · {[m.project, m.indicator].filter(Boolean).join(": ")}: {m.value} {m.unit} <span>{m.ref}</span></li>)])}</ul>
        </details>
      )}
      {data.allocations.map((a, k) => (
        <details className="gp-fold" key={k}>
          <summary>Allocation: {a.name} · as of {a.asOf || "date not printed"} · {a.refs.join("; ")}</summary>
          <div className="gp-scroll"><table className="data gp-t">
            <thead><tr><th>Category</th><th>Financed or refinanced</th><th className="num">Amount, {a.unit}</th><th className="num">Share</th></tr></thead>
            <tbody>
              {a.lines.map((l, j) => <tr key={j}><td className="w">{l.category}</td><td className="w">{l.basis}</td><td className="num">{n(l.amount)}</td><td className="num">{l.share === null ? "" : `${l.share}%`}</td></tr>)}
              <tr><td><b>Printed total</b></td><td /><td className="num">{a.total === null ? "" : n(a.total)}</td><td /></tr>
            </tbody>
          </table></div>
        </details>
      ))}
      {data.scoreAllocations.length > 0 && <p className="note">Hand-read allocation snapshots found by the run: {data.scoreAllocations.filter((x) => x.found).length} of {data.scoreAllocations.length}{data.scoreAllocations.some((x) => !x.found) ? ` (not found: ${data.scoreAllocations.filter((x) => !x.found).map((x) => x.snapshot).join("; ")})` : ""}.</p>}

      {data.unmapped.length > 0 && (
        <details className="gp-fold">
          <summary>Table rows read but not matched to a datapoint ({data.unmapped.length})</summary>
          <p className="note">Rows the run transcribed and left untagged. Worth a look for datapoints the definitions are missing.</p>
          <ul className="gp-press">{data.unmapped.map((u, k) => <li key={k}>{u.ref} · {u.label} <span>{u.table}</span></li>)}</ul>
        </details>
      )}
    </div>
  );
}
