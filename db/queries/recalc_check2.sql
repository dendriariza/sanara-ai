\pset pager off
\pset format unaligned
\pset fieldsep ' | '
select 'W', e.indicator_id, e.page, e.pass_no, e.disclosed, e.value_normalised, e.gate_quote, left(regexp_replace(coalesce(e.raw_json::jsonb->>'why_not','') || ' || ' || coalesce(e.boundary_note,''),'\s+',' ','g'),420), left(regexp_replace(coalesce(e.quote,''),'\s+',' ','g'),160),
       e.raw_json::jsonb->'calc_numerator', e.raw_json::jsonb->'calc_denominator'
from extractions e join extraction_runs r using (run_id)
where r.prompt_version='p1.3' and e.ticker='KKGI' and e.indicator_id in ('I01','I02') order by 2,3,4;
select 'T', page, indicator_id, source, confidence from page_triage where run_id='run_20261112T200357_1d145c' and indicator_id in ('I01','I02','G10','J01','J02') and source<>'keyword' order by 2,3;
select 'LAY22 ' || text_layout from document_pages where doc_id='KKGI_SR_2025_c5f421ac' and page=22;
