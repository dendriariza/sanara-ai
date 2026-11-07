-- Read-only: progress of the latest extraction run(s).
select run_id, started_at, finished_at, status, taxonomy_version, n_pages_scanned, n_pages_sent, n_candidates,
       input_tokens, output_tokens, cost_usd_est
from extraction_runs order by started_at desc limit 2;
select e.run_id, count(*) filter (where pass_no = 1) as pairs, count(distinct indicator_id) as datapoints,
       count(*) filter (where pass_no = 1 and disclosed) as disclosed_p1, min(e.created_at), max(e.created_at)
from extractions e where e.run_id = (select run_id from extraction_runs order by started_at desc limit 1) group by 1;
select count(*) as triage_rows, count(distinct page) as pages, count(distinct indicator_id) as datapoints
from page_triage where run_id = (select run_id from extraction_runs order by started_at desc limit 1);
