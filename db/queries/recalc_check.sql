select e.ticker, e.indicator_id, e.page, e.pass_no, e.disclosed, e.value_normalised v, e.agreement agr, e.gate_quote gq, e.gate_period gp, e.qc_primary prim, e.qc_rank rk,
       left(e.boundary_note, 150) note, left(e.quote, 90) quote
from extractions e join extraction_runs r using (run_id)
where r.prompt_version = 'p1.2' and e.ticker = 'KKGI' and (e.disclosed or e.qc_primary) order by e.indicator_id, e.page, e.pass_no;
