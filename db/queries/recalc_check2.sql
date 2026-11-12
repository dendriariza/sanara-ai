\pset pager off
\pset format unaligned
\pset fieldsep ' | '
select 'KKGI', o.indicator_id, o.value_num, o.unit, o.page, o.review_state, o.disclosure_status, left(regexp_replace(o.scope_note,'\s+',' ','g'),140), left(regexp_replace(o.quote,'\s+',' ','g'),60)
from v_observations_current o where o.ticker='KKGI' and o.indicator_id in ('G10','I01','I02','J01','J02','T01','J07') order by 2;
with prim as (
  select distinct on (e.ticker, e.indicator_id) e.* from extractions e
  where e.qc_primary and e.qc_status='pending' and e.pass_no=1 and e.ticker = any(string_to_array('BBCA,BBTN,BBNI,BMRI,BRIS,NISP,MEGA,BJTM,BDMN,AADI,BYAN,PTBA,ITMG,BUMI,INDY,GEMS,HRUM,KKGI,MBAP', ','))
  order by e.ticker, e.indicator_id, e.created_at desc),
held as (
  select p.* from prim p where p.source_kind='page' and p.disclosed and not exists (
    select 1 from observations o where o.ticker=p.ticker and o.indicator_id=p.indicator_id and o.period_fy=p.period_fy and o.superseded_by is null
      and o.review_state <> 'withdrawn' and o.disclosure_status not in ('not_disclosed','not_applicable')))
select 'HELD', case when indicator_id in ('J07','P02') and value_normalised = 100 and gate_quote is false then 'all employees = 100, no figure printed'
                    when gate_unit is false and gate_quote is not false and gate_period is not false then 'unit word not recognised or scale'
                    when agreement <> 'agree' and gate_quote is not false then 'second pass did not confirm'
                    when gate_period is false then 'year check failed'
                    when gate_quote is false then 'quote or calculation check failed' else 'other' end as reason, count(*), string_agg(ticker || ' ' || indicator_id, ', ' order by ticker, indicator_id)
from held group by 2 order by 3 desc;
select 'TOTALS', review_state, (disclosure_status not in ('not_disclosed','not_applicable')) as has_value, count(*) from v_observations_current
where ticker = any(string_to_array('BBCA,BBTN,BBNI,BMRI,BRIS,NISP,MEGA,BJTM,BDMN,AADI,BYAN,PTBA,ITMG,BUMI,INDY,GEMS,HRUM,KKGI,MBAP', ',')) group by 2,3 order by 2,3;
select 'I01', o.ticker, o.value_num, o.page from v_observations_current o where o.indicator_id='I01' and o.disclosure_status <> 'not_disclosed' order by 2;
select 'I02', o.ticker, o.value_num, o.page from v_observations_current o where o.indicator_id='I02' and o.disclosure_status <> 'not_disclosed' order by 2;
