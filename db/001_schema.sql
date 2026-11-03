-- SANARA Intelligence — core schema (Postgres / Supabase)
-- Design principles
--   1. Point-in-time: observations are never overwritten. A restatement inserts a new row
--      and sets superseded_by on the old one. Queries use the view v_observations_current.
--   2. Provenance is mandatory: every observation carries document, page, verbatim quote,
--      extraction method and (where applicable) model id/version. No value without a source.
--   3. Assessments are versioned against a methodology version (SR 11-7 discipline):
--      a tier can always be traced to the exact observations and rules that produced it.
--   4. Partner data enters through the same tables as the internal pipeline; `source_org`
--      and `contributor_id` record who put the row there.

create extension if not exists "pgcrypto";

-- ---------------------------------------------------------------------------
-- Reference data
-- ---------------------------------------------------------------------------
create table issuers (
  ticker            text primary key,                 -- IDX code, e.g. 'ADRO'
  name              text not null,
  former_name       text,
  sector_idx        text not null,                    -- IDX-IC sector
  subsector_idx     text,
  listing_board     text,                             -- Main / Development / etc.
  is_soe            boolean not null default false,   -- BUMN flag (affects OJK/PSPK scope)
  universe_tag      text[] not null default '{}',     -- e.g. {'LQ45','IDX80'}
  coverage_status   text not null default 'not_covered'
                    check (coverage_status in ('covered','in_progress','not_covered')),
  coverage_since    date,
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now()
);

create table documents (
  doc_id            text primary key,                 -- deterministic: {ticker}_{type}_{fy}_{sha8}
  ticker            text not null references issuers(ticker),
  doc_type          text not null check (doc_type in ('annual_report','sustainability_report','idx_financials','other')),
  fiscal_year       int  not null,
  language          text not null default 'id',
  title             text,
  source_url        text,
  storage_path      text,                             -- Supabase Storage path to the PDF/XLSX
  sha256            text not null,
  page_count        int,
  published_date    date,
  retrieved_at      timestamptz not null default now(),
  assurance_provider text,                            -- external assurer named in the report, if any
  assurance_level   text check (assurance_level in ('reasonable','limited','none','unclear')),
  assurance_standard text,                            -- e.g. ISAE 3000, AA1000AS
  unique (ticker, doc_type, fiscal_year, sha256)
);

-- Indicator taxonomy with cross-framework mappings. One row per indicator.
create table indicators (
  indicator_id      text primary key,                 -- SANARA code, e.g. 'ENV.GHG.S1'
  label             text not null,
  pillar            text not null check (pillar in ('E','S','G','X')),   -- X = cross-cutting/disclosure quality
  unit_default      text,
  value_type        text not null check (value_type in ('numeric','boolean','text','categorical')),
  gri               text[],                           -- e.g. {'305-1'}
  ojk_pojk51        text[],                           -- POJK 51/2017 annex references
  ojk_pspk          text[],                           -- PSPK 1 / PSPK 2 paragraph refs
  sasb              text[],                           -- sector-specific codes, may be several
  tcfd              text[],                           -- Governance / Strategy / Risk Mgmt / Metrics&Targets
  issb              text[],                           -- IFRS S1 / S2 paragraph refs
  definition        text,
  methodology_note  text,
  sort_order        int not null default 1000
);

-- ---------------------------------------------------------------------------
-- Facts (point-in-time)
-- ---------------------------------------------------------------------------
create table observations (
  obs_id            uuid primary key default gen_random_uuid(),
  ticker            text not null references issuers(ticker),
  indicator_id      text not null references indicators(indicator_id),
  period_fy         int  not null,                    -- fiscal year the value describes
  period_end        date,                             -- explicit period end if not calendar FY
  value_num         numeric,
  value_text        text,
  value_bool        boolean,
  unit              text,
  scope_note        text,                             -- boundary / consolidation note as disclosed
  -- provenance (mandatory)
  doc_id            text not null references documents(doc_id),
  page              int  not null,
  quote             text not null,                    -- verbatim, as printed
  quote_verified    boolean not null default false,   -- human spot-check done
  extraction_method text not null check (extraction_method in ('manual','rule','llm','partner')),
  extraction_model  text,                             -- e.g. 'claude-sonnet-4-5', with version
  extraction_run_id text,                             -- pipeline run id for reproducibility
  confidence        numeric check (confidence between 0 and 1),
  -- lineage
  source_org        text not null default 'SANARA',   -- who contributed the row
  contributor_id    uuid,                             -- auth.users id if partner-contributed
  as_of             timestamptz not null default now(),
  superseded_by     uuid references observations(obs_id),
  supersede_reason  text,                             -- 'restatement' | 'correction' | 'better_source'
  is_sample         boolean not null default false,   -- demo/illustrative rows only; never shown as data
  created_at        timestamptz not null default now(),
  check (value_num is not null or value_text is not null or value_bool is not null)
);
create index on observations (ticker, indicator_id, period_fy);
create index on observations (doc_id);

create view v_observations_current as
  select * from observations where superseded_by is null;

-- Targets and commitments stated by the issuer (qualitative layer)
create table commitments (
  commitment_id     uuid primary key default gen_random_uuid(),
  ticker            text not null references issuers(ticker),
  topic             text not null,                    -- e.g. 'net_zero', 'coal_phase_down', 'water'
  statement         text not null,                    -- verbatim
  baseline_year     int,
  target_year       int,
  target_value      numeric,
  target_unit       text,
  is_quantified     boolean not null,
  is_time_bound     boolean not null,
  doc_id            text not null references documents(doc_id),
  page              int  not null,
  as_of             timestamptz not null default now(),
  superseded_by     uuid references commitments(commitment_id),
  is_sample         boolean not null default false
);

-- ---------------------------------------------------------------------------
-- Assessments (versioned outputs)
-- ---------------------------------------------------------------------------
create table methodology_versions (
  version           text primary key,                 -- '0.1', '0.2'
  effective_from    date not null,
  summary           text not null,
  doc_url           text,
  approved_by       text,
  created_at        timestamptz not null default now()
);

-- One row per issuer × FY × methodology version × layer; the roll-up is a separate row with layer='overall'.
create table assessments (
  assessment_id     uuid primary key default gen_random_uuid(),
  ticker            text not null references issuers(ticker),
  period_fy         int  not null,
  methodology_version text not null references methodology_versions(version),
  layer             text not null check (layer in (
                      'completeness','consistency','assurance','commitment_gap','specificity','taxonomy_alignment','overall')),
  tier              text check (tier in ('A','B','C','D','NR')),   -- NR = not rated
  score             numeric,
  rationale         text,
  evidence_obs_ids  uuid[] not null default '{}',     -- observations the result rests on
  analyst           text,
  reviewer          text,
  status            text not null default 'draft' check (status in ('draft','reviewed','published','withdrawn')),
  published_at      timestamptz,
  created_at        timestamptz not null default now(),
  unique (ticker, period_fy, methodology_version, layer)
);

-- ---------------------------------------------------------------------------
-- Access control (Supabase auth.users)
-- ---------------------------------------------------------------------------
create table profiles (
  user_id           uuid primary key,                 -- = auth.users.id
  email             text,
  org               text,
  role              text not null default 'viewer' check (role in ('admin','analyst','contributor','viewer')),
  created_at        timestamptz not null default now()
);

-- Partner API keys (hashed). Contributor writes go through the API, never direct DB access.
create table api_keys (
  key_id            uuid primary key default gen_random_uuid(),
  user_id           uuid not null references profiles(user_id),
  key_hash          text not null,
  label             text,
  scopes            text[] not null default '{read}',
  created_at        timestamptz not null default now(),
  revoked_at        timestamptz
);

-- Audit log for anything that changes published outputs
create table audit_log (
  id                bigserial primary key,
  at                timestamptz not null default now(),
  actor             uuid,
  action            text not null,
  table_name        text not null,
  row_id            text not null,
  detail            jsonb
);
