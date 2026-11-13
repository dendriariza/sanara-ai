-- Green Project Financing pilot: its own tables, separate from indicators / extractions / observations.
-- Written by pipeline/gpf_run.py. Row level security is on with no policies, so the publishable key cannot read them;
-- the staff page reads the results file the run commits (lib/gpf/run.json) until review is built on these tables.

create table if not exists gpf_runs (
  run_id              text primary key,
  doc                 text not null,
  ticker              text not null,
  fy                  int  not null,
  model               text,
  prompt_version      text,
  definitions_version text,
  pages_read          int,
  cost_usd            numeric,
  status              text,
  started_at          timestamptz,
  finished_at         timestamptz,
  summary             jsonb
);

-- one row per figure or statement as read on one page; nothing is overwritten
create table if not exists gpf_readings (
  id            bigserial primary key,
  run_id        text not null references gpf_runs(run_id) on delete cascade,
  kind          text not null check (kind in ('yearly_figure', 'policy_statement')),
  block         text not null,                    -- A to H, as in the definitions
  datapoint_id  text not null,
  year          int,
  value_num     numeric,
  value_raw     text,                             -- as printed, separators kept
  unit_printed  text,
  answer        text,                             -- for policy statements
  label         text,                             -- row label as printed
  table_title   text,
  page          int not null,
  quote         text,
  reading       text not null check (reading in ('agree', 'differ', 'one')),   -- the two readings of the page
  on_page       boolean,                          -- figure (or quote) found on the page text
  year_check    boolean,                          -- column position against the year; null = the table view cannot say
  is_primary    boolean not null default false,
  review_state  text not null default 'unreviewed' check (review_state in ('unreviewed', 'reviewed', 'corrected', 'rejected'))
);
create index if not exists gpf_readings_run on gpf_readings (run_id, datapoint_id, year);

create table if not exists gpf_instrument_fields (
  id             bigserial primary key,
  run_id         text not null references gpf_runs(run_id) on delete cascade,
  instrument_key text not null,                   -- kind|currency|phase|year issued
  field          text not null,
  value          text not null,
  page           int not null,
  reading        text not null,
  review_state   text not null default 'unreviewed'
);

-- use of proceeds: one snapshot per report and as-of date; a later snapshot never replaces an earlier one
create table if not exists gpf_allocation_lines (
  id             bigserial primary key,
  run_id         text not null references gpf_runs(run_id) on delete cascade,
  instrument_key text not null,
  as_of          text,
  category       text not null,
  basis          text,                            -- financed or refinanced, loan years, as printed
  amount         numeric,
  unit           text,
  share          numeric,
  printed_total  numeric,
  page           int not null,
  reading        text not null,
  review_state   text not null default 'unreviewed'
);

create table if not exists gpf_impacts (
  id             bigserial primary key,
  run_id         text not null references gpf_runs(run_id) on delete cascade,
  instrument_key text not null,
  project        text,
  indicator      text not null,
  value          text not null,
  unit           text,
  page           int not null,
  reading        text not null,
  review_state   text not null default 'unreviewed'
);

alter table gpf_runs              enable row level security;
alter table gpf_readings          enable row level security;
alter table gpf_instrument_fields enable row level security;
alter table gpf_allocation_lines  enable row level security;
alter table gpf_impacts           enable row level security;
