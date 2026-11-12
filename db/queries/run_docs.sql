-- Read-only: latest run, per document: pages extracted, primary rows by kind.
select run_id, status, finished_at, budget_usd, budget_hit, cost_usd_est, n_pages_extracted, n_calls from extraction_runs order by started_at desc limit 1;
select e.ticker, e.source_kind, count(*) filter (where e.qc_primary) as primary_rows, count(distinct e.page) as pages
from extractions e where e.run_id = (select run_id from extraction_runs order by started_at desc limit 1) and e.pass_no = 1 group by 1,2 order by 1,2;
