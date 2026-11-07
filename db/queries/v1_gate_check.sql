select e.indicator_id, e.page, e.pass_no, e.disclosed, e.gate_quote, e.gate_period, e.gate_unit, e.period_as_printed, left(e.quote,70) q
from extractions e join indicators i using (indicator_id)
where e.run_id='run_20261107T015430_67a628' and i.value_type='boolean' and e.disclosed order by 1,2,3;
select source, count(*) from page_triage where run_id='run_20261107T015430_67a628' group by 1;
select indicator_id, page, left(quote,90) from extractions where run_id='run_20261107T015430_67a628' and indicator_id in ('F02a','P01') and pass_no=1;
