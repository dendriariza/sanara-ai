-- 017: Tier 2 — issuers' official websites as a source. Idempotent.
-- A website crawl is stored as ONE document (doc_type web_snapshot) whose pages are the fetched URLs, so triage,
-- extraction, QC and provenance work exactly as for a PDF. Each page keeps its URL and retrieval time.

alter table documents drop constraint if exists documents_doc_type_check;
alter table documents add constraint documents_doc_type_check
  check (doc_type in ('annual_report','sustainability_report','idx_financials','web_snapshot','other'));
alter table documents add column if not exists source_tier int not null default 1;   -- 1 report, 2 official website

alter table document_pages add column if not exists source_url  text;
alter table document_pages add column if not exists retrieved_at timestamptz;

-- Seed URLs per issuer (the crawler also reads the site's sitemap). QC team can add rows.
create table if not exists issuer_web_sources (
  ticker     text not null references issuers(ticker),
  url        text not null,
  kind       text not null default 'seed',      -- seed | sustainability | careers | news | csr
  active     boolean not null default true,
  note       text,
  primary key (ticker, url)
);
alter table issuer_web_sources enable row level security;
drop policy if exists "staff read web sources" on issuer_web_sources;
create policy "staff read web sources" on issuer_web_sources for select using (public.app_role() in ('analyst','admin'));

insert into issuer_web_sources (ticker, url, kind) values
  ('BBRI', 'https://bri.co.id/sustainability', 'sustainability'),
  ('BBRI', 'https://bri.co.id/', 'seed'),
  ('BMRI', 'https://www.bankmandiri.co.id/', 'seed'),
  ('BBNI', 'https://www.bni.co.id/', 'seed'),
  ('BBCA', 'https://www.bca.co.id/', 'seed'),
  ('BBTN', 'https://www.btn.co.id/', 'seed')
on conflict do nothing;

-- When a Tier-2 value is approved, the confirmed gap from Tier 1 for the same datapoint/year is superseded
-- (handled in qc_import.py); the report-only absence stays in history.
