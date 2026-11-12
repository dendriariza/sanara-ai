\pset pager off
\pset format unaligned
\pset fieldsep ' | '
select 'ORPHAN', o.ticker, o.indicator_id, coalesce(o.value_num::text, o.value_bool::text, left(o.value_text,30)), o.page, o.review_state, o.disclosure_status
from v_observations_current o
where o.ticker in ('KKGI','GEMS','BDMN') and o.review_state='unreviewed'
  and not exists (select 1 from extractions e where e.ticker=o.ticker and e.indicator_id=o.indicator_id and e.period_fy=o.period_fy and e.qc_primary and e.qc_status='pending')
order by 2,3;
select 'ROWS', e.indicator_id, e.page, x.prompt_version, e.pass_no, e.disclosed, e.value_normalised, e.gate_quote, e.qc_primary, e.qc_rank_reason, left(regexp_replace(coalesce(e.raw_json::jsonb->>'why_not',''),'\s+',' ','g'),200)
from extractions e join extraction_runs x using (run_id) where e.ticker='KKGI' and e.indicator_id in (select o.indicator_id from v_observations_current o where o.ticker='KKGI' and o.review_state='unreviewed'
  and not exists (select 1 from extractions e2 where e2.ticker=o.ticker and e2.indicator_id=o.indicator_id and e2.qc_primary and e2.qc_status='pending')) and e.source_kind='page' order by 2,3,4,5;
