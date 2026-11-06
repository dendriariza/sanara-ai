-- 011: QC workbook moves to the Datapoints Methodology layout (pilot collection sheet).
-- Adds the methodology's per-row classifications to observations and the QC staging table.
-- Idempotent.

-- Disclosure status, as in "READ ME Methodology" > DISCLOSURE STATUS.
-- Stored as codes; the workbook shows the labels.
--   disclosed_quantitative  Disclosed – quantitative
--   disclosed_qualitative   Disclosed – qualitative
--   partially_disclosed     Partially disclosed
--   not_disclosed           Not disclosed
--   not_applicable          Not applicable
alter table observations add column if not exists disclosure_status text;
alter table observations add column if not exists green_specific    boolean not null default false;
alter table observations add column if not exists confidence_label  text;   -- High / Medium / Low (methodology scale)
alter table observations add column if not exists standard_ref      text;   -- "Standard Ref. Found in Report", as the report cites it

do $$ begin
  alter table observations add constraint observations_disclosure_status_chk
    check (disclosure_status in ('disclosed_quantitative','disclosed_qualitative','partially_disclosed','not_disclosed','not_applicable'));
exception when duplicate_object then null; end $$;
do $$ begin
  alter table observations add constraint observations_confidence_label_chk check (confidence_label in ('High','Medium','Low'));
exception when duplicate_object then null; end $$;

-- Backfill existing rows: a number or Y/N answer = quantitative; words only = qualitative.
update observations set disclosure_status =
  case when value_num is not null or value_bool is not null then 'disclosed_quantitative' else 'disclosed_qualitative' end
where disclosure_status is null;

-- Reviewer's classifications captured at QC time (copied to the observation on promotion).
alter table extractions add column if not exists qc_disclosure_status text;
alter table extractions add column if not exists qc_green_specific    boolean;
alter table extractions add column if not exists qc_confidence_label  text;
alter table extractions add column if not exists qc_standard_ref      text;
alter table extractions add column if not exists qc_corrected_quote   text;

-- Datapoint result type label for the workbook (Number / Y/N / Text / Category), derived from value_type.
create or replace function datapoint_result_type(vt text) returns text language sql immutable as $$
  select case vt when 'numeric' then 'Number' when 'boolean' then 'Y/N' when 'categorical' then 'Category' else 'Text' end
$$;
