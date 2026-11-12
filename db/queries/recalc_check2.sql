\pset pager off
\pset format unaligned
\pset fieldsep ' | '
select 'WHY', e.ticker, e.indicator_id, e.page, x.prompt_version pv, e.pass_no, e.disclosed, coalesce(e.value_normalised::text, e.value_bool::text,''), e.gate_quote, e.qc_rank,
       left(regexp_replace(coalesce(e.raw_json::jsonb->>'why_not','') || ' ## ' || coalesce(e.boundary_note,''),'\s+',' ','g'),330)
from extractions e join extraction_runs x using (run_id)
where ((e.ticker='BJTM' and e.indicator_id='I03') or (e.ticker='NISP' and e.indicator_id='M01') or (e.ticker='MEGA' and e.indicator_id='P04') or (e.ticker='BBTN' and e.indicator_id='I02' and e.page in (92,94)))
  and e.source_kind='page' and e.qc_status='pending' and (x.prompt_version='p1.3' or e.disclosed) order by 2,3,4,5,6;
