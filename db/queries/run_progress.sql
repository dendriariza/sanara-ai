\pset pager off
\pset format unaligned
\pset fieldsep ' | '
select 'RUN', run_id, status, started_at::time(0), n_pages_scanned, n_pages_sent, n_pages_extracted, n_calls, round(cost_usd_est::numeric,2) cost, budget_hit
from extraction_runs where started_at > now() - interval '3 hours' order by started_at desc limit 2;
select 'DOCS', count(distinct e.doc_id), string_agg(distinct e.ticker, ',') from extractions e
where e.run_id = (select run_id from extraction_runs order by started_at desc limit 1);
