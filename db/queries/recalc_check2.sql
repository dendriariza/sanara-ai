\pset pager off
\pset format unaligned
\pset fieldsep ' | '
with want(t,i) as (values ('BBCA','J01'),('BBCA','J02'),('BBCA','G10'),('BBTN','I02'),('BBNI','I02'),('BJTM','F02a'),('BJTM','G10'),('BJTM','I03'),('BMRI','J01'),('BMRI','J02'),('BMRI','G10'),
  ('ITMG','I02'),('HRUM','I02'),('HRUM','E05'),('NISP','M01'),('MEGA','P04'),('BRIS','I01'),('INDY','J04b'),('BMRI','G12'))
select 'NEW', e.ticker, e.indicator_id, e.page, x.prompt_version pv, e.source_kind k, coalesce(e.value_normalised::text, e.value_bool::text, left(e.value_text,20)) v, e.agreement, e.gate_quote gq, e.gate_period gp,
       coalesce(e.raw_json::jsonb->>'year_check','') yc, left(regexp_replace(coalesce(e.boundary_note,''),'\s+',' ','g'),260) note, left(regexp_replace(coalesce(e.quote,''),'\s+',' ','g'),150) quote
from extractions e join extraction_runs x using (run_id) join want w on w.t=e.ticker and w.i=e.indicator_id
where e.qc_primary and e.qc_status='pending' and e.pass_no=1 order by 2,3;
with want(t,i) as (values ('BBCA','J01'),('BBCA','G10'),('BJTM','F02a'),('BJTM','G10'),('BJTM','I03'),('NISP','M01'),('MEGA','P04'),('BMRI','G10'),('BBTN','I02'))
select 'OBS', o.ticker, o.indicator_id, coalesce(o.value_num::text, o.value_bool::text, left(o.value_text,20)), o.page, o.review_state, o.created_at::time(0), left(regexp_replace(o.quote,'\s+',' ','g'),110)
from observations o join want w on w.t=o.ticker and w.i=o.indicator_id where o.superseded_by is null order by 2,3,7;
select 'CAND', e.ticker, e.indicator_id, e.page, x.prompt_version, e.pass_no, e.disclosed, e.value_normalised, e.agreement, e.gate_quote, e.qc_rank, left(e.qc_rank_reason,150), left(regexp_replace(coalesce(e.quote,''),'\s+',' ','g'),100)
from extractions e join extraction_runs x using (run_id)
where ((e.ticker='BJTM' and e.indicator_id in ('G10','F02a')) or (e.ticker='BBCA' and e.indicator_id='J01')) and e.source_kind='page' and e.qc_status='pending' and e.disclosed and e.pass_no=1 and e.qc_rank is not null order by 2,3,e.qc_rank;
