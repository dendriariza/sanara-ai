-- 012: taxonomy v1.0 — Datapoints Methodology (green jobs / worker attributes) replaces the v0.x ESG indicator set.
-- Idempotent. Nothing is deleted: old indicators go to status='retired', old observations are superseded with a reason.

-- Pillars: D = General disclosure, W = Worker attribute (plus the old E/S/G/X kept for retired rows).
alter table indicators drop constraint if exists indicators_pillar_check;
alter table indicators add constraint indicators_pillar_check check (pillar in ('E','S','G','X','D','W'));

-- Methodology columns
alter table indicators add column if not exists theme          text;   -- Worker Priority Attribute (Compensation, Job Security, ...)
alter table indicators add column if not exists scope          text;   -- Company-wide | Green-specific
alter table indicators add column if not exists allowed_values text;   -- as written in the methodology sheet
alter table indicators add column if not exists scoring_rule   text;   -- "How to Score / Record", verbatim
alter table indicators add column if not exists typical_reference text;

do $$ begin
  alter table indicators add constraint indicators_scope_chk check (scope is null or scope in ('Company-wide','Green-specific'));
exception when duplicate_object then null; end $$;

-- Relax the indicator_id pattern: methodology ids are G01, J04a, F02b ...
-- (the id column is plain text; the pattern is enforced by taxonomy_import.py)

-- Retire ADRO's v0.x data: keep rows for audit, hide from current views.
-- A superseded_by pointer is required by the schema, so we point each row at itself and record the reason.
update observations
   set superseded_by = obs_id, supersede_reason = 'taxonomy_retired'
 where ticker = 'ADRO' and superseded_by is null and is_sample = false;
update examples set active = false where ticker = 'ADRO' and active;
update issuers set coverage_status = 'in_progress' where ticker = 'ADRO';

-- Issuer scope for the pilot: the five banks
update issuers set universe_tag = array_append(universe_tag, 'GJ-PILOT')
 where ticker in ('BBRI','BMRI','BBNI','BBCA','BBTN') and not ('GJ-PILOT' = any(universe_tag));
