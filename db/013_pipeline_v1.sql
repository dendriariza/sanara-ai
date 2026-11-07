-- 013: pipeline v1 — per-page batched extraction, best-page selection for QC, gap (not-disclosed) findings,
-- document-level datapoints, per-run budget. Idempotent.

-- Page classification from ingest/triage (index, contents, glossary pages are not extraction sources)
alter table document_pages add column if not exists page_kind text;   -- body | toc | index | glossary | form | blank
create index if not exists document_pages_kind_idx on document_pages (doc_id, page_kind);

-- Best-page selection: one primary candidate per (ticker, datapoint, year) goes to QC; the rest are supporting
alter table extractions add column if not exists qc_primary      boolean;   -- true = shown as the row to review
alter table extractions add column if not exists qc_rank         int;       -- 1 = best
alter table extractions add column if not exists qc_rank_reason  text;      -- why it ranked where it did
alter table extractions add column if not exists source_kind     text not null default 'page';
--   page      extracted from a report page by the model
--   rule      derived by code from the documents table (G01, G02)
--   manual    row created empty for the reviewer to fill from an external source (E03, E04)
--   gap       no candidate found anywhere in the document: a Not-disclosed finding for the reviewer to confirm

-- Gap and manual rows have no page: page 0 = "document as a whole"
-- (extractions.page has no FK to document_pages, so 0 is allowed)

-- Observations may now record a confirmed absence (methodology: "a gap is a finding")
alter table observations drop constraint if exists observations_check;
alter table observations drop constraint if exists observations_value_or_gap_chk;
alter table observations add constraint observations_value_or_gap_chk check (
  value_num is not null or value_text is not null or value_bool is not null
  or disclosure_status in ('not_disclosed','not_applicable')
);
alter table observations drop constraint if exists observations_extraction_method_check;
alter table observations add constraint observations_extraction_method_check
  check (extraction_method in ('manual','rule','llm','partner'));

-- Per-run budget and page accounting
alter table extraction_runs add column if not exists budget_usd      numeric;
alter table extraction_runs add column if not exists budget_hit      boolean not null default false;
alter table extraction_runs add column if not exists n_pages_skipped int default 0;   -- toc/index/glossary/blank
alter table extraction_runs add column if not exists n_calls         int default 0;
alter table extraction_runs add column if not exists n_pages_extracted int default 0;

-- Public view: gaps are shown as such (value null, status not_disclosed) — current rows only
create or replace view v_observations_current as
  select * from observations where superseded_by is null;
