-- Extraction + QC layer. Idempotent.
-- Flow: taxonomy workbook -> taxonomy_versions/indicators -> extraction_runs -> extractions (staging)
--       -> QC decision -> observations (qualified) + examples (learning bank)

-- ---------------------------------------------------------------------------
-- Taxonomy versioning (the QC team's workbook, imported)
-- ---------------------------------------------------------------------------
create table if not exists taxonomy_versions (
  version        text primary key,            -- e.g. '0.2' or '0.2-draft+2026-11-03'
  imported_at    timestamptz not null default now(),
  imported_by    text,
  file_sha256    text not null,
  n_indicators   int not null,
  notes          text,
  is_current     boolean not null default false
);
create unique index if not exists taxonomy_one_current on taxonomy_versions (is_current) where is_current;

alter table indicators add column if not exists taxonomy_version   text references taxonomy_versions(version);
alter table indicators add column if not exists label_id           text;
alter table indicators add column if not exists unit_allowed       text[];
alter table indicators add column if not exists multiplier_words   text[];
alter table indicators add column if not exists boundary_rule      text;
alter table indicators add column if not exists period_rule        text;
alter table indicators add column if not exists keywords_id        text[];
alter table indicators add column if not exists keywords_en        text[];
alter table indicators add column if not exists negative_keywords  text[];
alter table indicators add column if not exists example_quotes     text[];
alter table indicators add column if not exists extraction_notes   text;
alter table indicators add column if not exists qc_notes           text;
alter table indicators add column if not exists status             text not null default 'active';
alter table indicators add column if not exists owner              text;

-- Full history of every taxonomy version (indicators table holds only the current one)
create table if not exists indicator_versions (
  taxonomy_version text not null references taxonomy_versions(version),
  indicator_id     text not null,
  row_json         jsonb not null,
  primary key (taxonomy_version, indicator_id)
);

-- ---------------------------------------------------------------------------
-- Extraction runs and staging rows
-- ---------------------------------------------------------------------------
create table if not exists extraction_runs (
  run_id            text primary key,
  started_at        timestamptz not null default now(),
  finished_at       timestamptz,
  taxonomy_version  text not null references taxonomy_versions(version),
  prompt_version    text not null,
  model_triage      text,
  model_extract     text,
  doc_ids           text[] not null default '{}',
  n_pages_scanned   int default 0,
  n_pages_sent      int default 0,
  n_candidates      int default 0,
  input_tokens      bigint default 0,
  output_tokens     bigint default 0,
  cost_usd_est      numeric,
  status            text not null default 'running' check (status in ('running','done','failed')),
  notes             text
);

create table if not exists page_triage (
  run_id        text not null references extraction_runs(run_id),
  doc_id        text not null,
  page          int  not null,
  indicator_id  text not null,
  source        text not null check (source in ('keyword','model')),
  confidence    numeric,
  primary key (run_id, doc_id, page, indicator_id)
);

create table if not exists extractions (
  extraction_id     uuid primary key default gen_random_uuid(),
  run_id            text not null references extraction_runs(run_id),
  doc_id            text not null references documents(doc_id),
  ticker            text not null,
  indicator_id      text not null,
  period_fy         int  not null,
  page              int  not null,
  pass_no           int  not null check (pass_no in (1,2)),
  pair_id           uuid not null,                       -- same for pass 1 and 2 of one (doc, indicator, page)
  -- model output, as returned
  value_num         numeric,
  value_text        text,
  value_bool        boolean,
  unit_as_printed   text,
  multiplier_as_printed text,
  period_as_printed text,
  boundary_note     text,
  quote             text,
  model_confidence  numeric,
  disclosed         boolean not null default true,       -- model says indicator is not on this page
  raw_json          jsonb,
  -- mechanical gates (computed in code, never by the model)
  value_normalised  numeric,                             -- after multiplier/unit normalisation
  unit_normalised   text,
  gate_quote        boolean,                             -- quote found verbatim on page text
  gate_period       boolean,                             -- period_as_printed matches period_fy
  gate_unit         boolean,                             -- unit in indicator.unit_allowed
  -- pairing
  agreement         text check (agreement in ('agree','disagree','single')),
  -- QC
  qc_status         text not null default 'pending' check (qc_status in ('pending','approved','corrected','rejected','deferred')),
  qc_by             text,
  qc_at             timestamptz,
  qc_reason_code    text,
  qc_corrected_num  numeric,
  qc_corrected_text text,
  qc_corrected_bool boolean,
  qc_corrected_unit text,
  qc_corrected_page int,
  qc_note           text,
  promoted_obs_id   uuid references observations(obs_id),
  created_at        timestamptz not null default now()
);
create index if not exists extractions_pair_idx on extractions (pair_id);
create index if not exists extractions_qc_idx on extractions (qc_status, ticker, indicator_id);
create index if not exists extractions_run_idx on extractions (run_id);

create table if not exists qc_reason_codes (
  code           text primary key,
  label          text not null,
  feeds_back_to  text
);
insert into qc_reason_codes (code, label, feeds_back_to) values
 ('wrong_period','Value read from the wrong fiscal-year column','period_rule / extraction_notes'),
 ('wrong_unit_multiplier','Unit or multiplier (ribu/juta/miliar) misread','unit_allowed / multiplier_words'),
 ('wrong_boundary','Parent vs consolidated, or scope/category boundary wrong','boundary_rule'),
 ('quote_not_supporting','Quote exists but does not support the value','extraction_notes'),
 ('not_disclosed','Indicator is not actually disclosed on this page/report','keywords / negative_keywords'),
 ('duplicate','Same disclosure already captured from another page','triage'),
 ('wrong_indicator','Value belongs to a different indicator','definition / negative_keywords'),
 ('other','Other — see note','')
on conflict (code) do update set label = excluded.label, feeds_back_to = excluded.feeds_back_to;

-- Learning bank: approved rows become few-shot examples for the extractor
create table if not exists examples (
  example_id     uuid primary key default gen_random_uuid(),
  indicator_id   text not null,
  extraction_id  uuid references extractions(extraction_id),
  ticker         text,
  sector_idx     text,
  period_fy      int,
  quote          text not null,
  value_repr     text not null,                 -- human-readable value + unit as approved
  page           int,
  approved_by    text,
  added_at       timestamptz not null default now(),
  active         boolean not null default true
);
create index if not exists examples_ind_idx on examples (indicator_id, active);

-- Qualified rows keep the trail back to staging + dictionary version
alter table observations add column if not exists extraction_id    uuid references extractions(extraction_id);
alter table observations add column if not exists taxonomy_version text;

-- Gold set (hand-extracted truth) for evaluation
create table if not exists gold_observations (
  gold_id        uuid primary key default gen_random_uuid(),
  ticker         text not null,
  indicator_id   text not null,
  period_fy      int  not null,
  doc_id         text references documents(doc_id),
  page           int,
  value_num      numeric,
  value_text     text,
  value_bool     boolean,
  unit           text,
  quote          text,
  entered_by     text,
  entered_at     timestamptz not null default now(),
  unique (ticker, indicator_id, period_fy)
);

create table if not exists eval_runs (
  eval_id          uuid primary key default gen_random_uuid(),
  run_id           text references extraction_runs(run_id),
  taxonomy_version text,
  prompt_version   text,
  at               timestamptz not null default now(),
  n_gold           int,
  precision        numeric,
  recall           numeric,
  by_indicator     jsonb
);

-- RLS: all of this is staff-only
do $$ declare t text; begin
  foreach t in array array['taxonomy_versions','indicator_versions','extraction_runs','page_triage','extractions',
                           'qc_reason_codes','examples','gold_observations','eval_runs'] loop
    execute format('alter table %I enable row level security', t);
    execute format('drop policy if exists "staff read %s" on %I', t, t);
    execute format('create policy "staff read %s" on %I for select using (exists (select 1 from profiles p where p.user_id = auth.uid() and p.role in (''admin'',''analyst'')))', t, t);
  end loop;
end $$;
