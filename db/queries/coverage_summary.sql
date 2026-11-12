-- Read-only: per company, latest extracted report: figures found, not found, held for review; and spend per run tonight.
with latest as (
  select distinct on (e.ticker) e.ticker, e.run_id from extractions e where e.source_kind in ('page','gap') and e.qc_primary
  order by e.ticker, e.created_at desc)
select e.ticker, count(*) filter (where e.source_kind='page' and e.pass_no=1) as found,
       count(*) filter (where e.source_kind='gap') as not_found,
       count(*) filter (where e.source_kind='page' and e.pass_no=1 and (e.gate_quote is false or e.gate_period is false)) as failed_checks
from extractions e join latest l using (ticker, run_id) where e.qc_primary group by 1 order by 1;
select run_id, status, round(cost_usd_est::numeric, 2) as cost from extraction_runs where started_at > now() - interval '12 hours' order by started_at;
