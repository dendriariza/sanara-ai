# Extraction & QC — operating guide

The "qualified database" is `observations`. Nothing enters it without a human decision. Everything upstream is staging.

```
taxonomy/SANARA_Indicator_Taxonomy.xlsx   (QC team edits)        ──taxonomy_import.py──▶  indicators (versioned)
PDF reports                                ──ingest.py──▶  documents + document_pages (+ Storage)
                                           ──triage.py──▶  page_triage           keyword prefilter → cheap model confirms
                                           ──extract.py─▶  extractions (staging) two strong-model passes + mechanical gates
                                           ──qc_export.py▶ QC_*.xlsx             reviewer decides in Excel
                                           ──qc_import.py▶ observations (qualified) + examples (learning bank)
                                           ──eval.py────▶  eval_runs             recall/precision vs gold set, per version
```

## One-time setup

1. Supabase SQL editor: run `db/004_document_pages.sql` then `db/005_extraction.sql` (both idempotent); for batch mode also `db/026_llm_batch.sql`.
2. GitHub repo → Settings → Secrets and variables → Actions → **Secrets**: `DATABASE_URL` (session pooler URI), `SUPABASE_URL`,
   `SUPABASE_SECRET_KEY`, `ANTHROPIC_API_KEY` (console.anthropic.com → API keys; set a monthly spend limit there, e.g. $300).
   **Variables** (optional): `MODEL_TRIAGE`, `MODEL_EXTRACT` — defaults in `pipeline/llm.py`; confirm current model ids at docs.claude.com.
3. Import the taxonomy: `python3 -I pipeline/taxonomy_import.py --version 0.2 --by "Name"` (needs `DATABASE_URL` locally, or run once from
   a Jupyter cell). The workbook becomes the QC team's file from this point.

## Daily loop

| Step | Who | Where | Command / action |
|---|---|---|---|
| Ingest PDFs | engineer / you | laptop or Jupyter (needs the files) | `python3 -I pipeline/ingest.py --dir ~/reports` |
| Extract | anyone | GitHub → Actions → **extraction** → Run workflow | leave doc_ids empty = all un-extracted docs; or paste doc_ids. Start with `limit=10` on one doc to see cost and quality. |
| Review | QC team | Excel | download the `qc-workbooks-run_…` artifact from the Actions run; one file per ticker; fill DECISION / corrected_* / REASON_CODE / note / reviewer |
| Import decisions | QC team or you | GitHub | drop the reviewed .xlsx into `qc_reviewed/` on main (GitHub web upload works). The **qc-import** workflow runs, promotes approvals, moves the file to `qc_imported/`. |
| See it live | — | sanara-ai.vercel.app | within 5 minutes: observation counts, issuer pages show approved values with quotes |
| Improve | QC team | the taxonomy workbook | edit keywords / rules / notes; add a Changelog row; re-import as a new version; the next run's `eval.py` shows the change |

## Gold set (do this first — it is what makes the numbers mean anything)

`python3 -I pipeline/eval.py --gold-template > gold.csv`, hand-fill ~25 values per ticker across indicators and both FYs
(value as printed, page, verbatim quote), then `python3 -I pipeline/eval.py --load-gold gold.csv --by "Name"`.
Every extraction run then reports recall and precision per indicator against it.

## Reading a QC workbook

- **Green** rows: both passes agree and all gates pass → usually approve after a glance at the page.
- **Amber**: passes disagree → read both quotes; one is often the prior-year column or a parent-only figure.
- **Red**: a mechanical gate failed. `gate_quote ✗` means the quote is not verbatim on the page — treat as suspect until you open the PDF.
- `defer` sends the row to the other reviewer (four-eyes on the hard ones only).

## Cost control

Triage uses the cheap model on keyword-candidate pages only; extraction uses the strong model twice per (page, indicator).
Expect low single-digit USD per report. `extraction_runs.input_tokens/output_tokens` record usage per run; the Anthropic console
spend limit is the hard stop.

**Batch mode (16 Nov 2026, default on).** Triage, extraction and the Green Project Financing reader send their calls through the
Message Batches API, which bills input and output at half price. A run now waits for each batch (usually minutes, at most an hour
is typical; the API allows 24 h) instead of getting answers one by one, so runs take longer. How it works (`pipeline/llm.py`):
- Triage: every page's request for a document goes in one batch. Extraction: pages go in batches of `BATCH_PAGES` (60); the
  `--budget` cap is checked between batches, so a run can overshoot it by up to one batch. GPF: all chosen pages in one batch,
  so its per-document budget is a record of spend, not a stop.
- Answers are matched to requests by a hash of the exact request. Anything a batch did not answer (errored, expired, or the
  JSON-only retry after an empty answer) is called live at full price, as before.
- With `db/026_llm_batch.sql` applied, answers and in-flight batch ids are stored, so a run that is stopped (job timeout,
  cancelled) and started again waits for its batch or reuses its answers instead of paying twice. Without it, memory only.
- The website chat (`app/api/ask`) is unchanged: it answers live.
- Turn off with the repo variable `LLM_BATCH=0`. Cost estimates in `extraction_runs.cost_usd_est` apply the 50% batch rate and the
  5.5 Sonnet/Opus cache-read rate (5% of input); check list prices in `PRICES` against the console before relying on them.

## Model risk notes (for the governance page / an examiner)

Prompts are versioned (`PROMPT_VERSION` in `pipeline/common.py`), taxonomy is versioned, every staged row records model id, run id,
taxonomy version, prompt version, and the three mechanical gate results. Approved rows carry reviewer identity and timestamp.
Changes to prompts or taxonomy are compared on the gold set before use (`eval.py --compare`).

## p1.2 (12 Nov 2026): calculated values and consistency checks

- **Calculated values.** Where the methodology allows a calculation (female employees, women in management, turnover rate, ESG unit headcount) or a headcount is printed only as a male / female split (total, permanent, contract employees), the model returns the printed inputs and the code does the arithmetic (`common.calc_value`). A calculated row passes only if every input is in the quote as a whole number, the quote is on the page, both passes reach the same figure, and there are at most 12 inputs. The working is stored in the note ("Calculated: 92 ÷ (640 + 92) × 100 = 12.57").
- **Women in management** calculated from a level table counts mid-level and above; the levels counted are named in the note.
- **Figure-in-quote check** now matches whole numbers. The earlier digit-string match could span two table cells. Small counts written as words (zero, two, tidak ada) are accepted.
- **Checks in `finalize.py`:** a calculated share of total employees must divide by a total-employees figure found in the report; permanent + contract cannot exceed total employees; a calculated figure that another page contradicts by more than 0.5 points is held back; a money figure below one unit of its recording scale is held back; when both passes agree and only the second quoted the figure verbatim, its quote is used.
- **`recalc.py`** re-reads only the pages needed for datapoints without a published value. Workforce datapoints are asked on every page where any of them was found, because the gender and level tables rarely contain the keywords.
- **Still held back by design, pending a decision:** "all employees are enrolled" recorded as 100 with no figure printed (J07, P02); headcounts whose printed unit word is not in the unit list.

## p1.3 (12 Nov 2026): reading tables

- **Table view** (`layout.py`, `document_pages.text_layout`). The page's words are placed on a character grid so a table row stays one line and a header sits above its column. It is built after the language filter (the Indonesian prose column is dropped first on bilingual reports) and only for pages with table rows. Pass 1 reads the normal text plus the table view.
- **Year by column position.** `year_of_value` finds the value's row in the table view and the year header above it. Cells are assigned to headers by order (equal groups per header, which covers two- and three-level headers) and by distance as a weaker fallback. It confirms the requested year, or rejects only on firm evidence; it returns "cannot say" for sentences, tables with no year header, a header mixed with data, or when another table starts in between. Then the model's own label is used, as before.
- **Second pass reads the page image** rendered from the stored PDF. Its figures must appear in the page text. Agreement now comes from two different readings of the page.
- **Workforce datapoints** (total, permanent, contract, female employees, women in management) are asked together on any page where one of them was found.
- **Quotes** may hold several table rows, one per line; each line must be on the page.
- Pilot (KKGI, GEMS, BDMN): 42 datapoints with a clean value, 38 equal to the published value, 4 new, 1 conflict inside the report (GEMS total employees 596 vs 674). Pilot rows are stored as non-primary candidates; nothing was published from them.
