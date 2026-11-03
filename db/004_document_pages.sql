-- Phase 1: per-page text store for every ingested document.
-- One row per page. Text is what PyMuPDF extracts; scanned pages have char_count ~0 and needs_ocr = true.
-- Embeddings (Phase 6) are added to this table later with `alter table ... add column embedding vector(...)`.

create table if not exists document_pages (
  doc_id        text not null references documents(doc_id) on delete cascade,
  page          int  not null,                 -- 1-based, matches the PDF viewer and the provenance `page` column
  text          text not null default '',
  char_count    int  not null default 0,
  has_tables    boolean not null default false, -- heuristic: many short numeric lines
  needs_ocr     boolean not null default false,
  lang_guess    text,                           -- 'id' | 'en' | 'mixed' | null (cheap heuristic, not authoritative)
  created_at    timestamptz not null default now(),
  primary key (doc_id, page)
);
create index if not exists document_pages_doc_idx on document_pages (doc_id);

-- Full-text search index (Phase 3 pre-filter uses this before any model call)
alter table document_pages add column if not exists tsv tsvector
  generated always as (to_tsvector('simple', coalesce(text, ''))) stored;
create index if not exists document_pages_tsv_idx on document_pages using gin (tsv);

alter table document_pages enable row level security;
drop policy if exists "staff read pages" on document_pages;
create policy "staff read pages" on document_pages for select
  using (exists (select 1 from profiles p where p.user_id = auth.uid() and p.role in ('admin','analyst')));
-- Public never reads raw page text (issuer copyright); the site shows quotes only, via observations.

-- Ingest run log, so every document row can be traced to the run that produced it
create table if not exists ingest_runs (
  run_id       text primary key,
  started_at   timestamptz not null default now(),
  finished_at  timestamptz,
  tool_version text,
  n_documents  int default 0,
  n_pages      int default 0,
  notes        text
);
alter table ingest_runs enable row level security;
