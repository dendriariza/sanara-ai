\pset pager off
\pset format unaligned
\pset fieldsep ' | '
select 'MEGA', e.run_id, e.page, e.pass_no, e.value_normalised, e.agreement, e.gate_quote, e.qc_primary, jsonb_array_length(coalesce(e.raw_json::jsonb->'calc_numerator','[]'::jsonb)) nnum,
       jsonb_array_length(coalesce(e.raw_json::jsonb->'calc_denominator','[]'::jsonb)) nden, jsonb_typeof(e.raw_json::jsonb) typ, right(regexp_replace(coalesce(e.boundary_note,''), '\s+', ' ', 'g'), 260)
from extractions e where e.ticker='MEGA' and e.indicator_id='I02' and e.disclosed order by e.created_at, e.page, e.pass_no;
select 'BDMN', e.run_id, r.prompt_version, e.indicator_id, e.page, e.pass_no, e.value_normalised, e.unit_normalised, e.agreement, e.gate_quote, e.gate_period, e.gate_unit, e.qc_primary, e.qc_rank, left(e.qc_rank_reason,150)
from extractions e join extraction_runs r using (run_id) where e.ticker='BDMN' and e.indicator_id in ('G14a') and e.disclosed order by e.created_at, e.page, e.pass_no;
select 'BDMN-OBS', o.indicator_id, o.value_num, o.review_state, o.disclosure_status, o.created_at from observations o where o.ticker='BDMN' and o.indicator_id in ('G14a','I01') order by o.created_at;
select 'G10J', o.ticker, o.indicator_id, o.value_num, o.review_state from observations o where o.ticker in ('BBCA','BBTN','AADI','ITMG','MBAP','KKGI') and o.indicator_id in ('G10','J01','J02') and o.superseded_by is null and o.review_state<>'withdrawn' order by 2,3;
