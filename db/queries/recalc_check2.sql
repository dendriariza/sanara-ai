\pset pager off
\pset format unaligned
\pset fieldsep ' | '
with tk as (select unnest(string_to_array('BBCA,BBTN,BBNI,BMRI,BRIS,NISP,MEGA,BJTM,BDMN,AADI,BYAN,PTBA,ITMG,BUMI,INDY,GEMS,HRUM,KKGI,MBAP', ',')) t),
prim as (
  select distinct on (e.ticker, e.indicator_id) e.* from extractions e join tk on tk.t=e.ticker
  where e.qc_primary and e.qc_status='pending' and e.pass_no=1 order by e.ticker, e.indicator_id, e.created_at desc),
held as (
  select p.* from prim p where p.source_kind='page' and p.disclosed and not exists (
    select 1 from observations o where o.ticker=p.ticker and o.indicator_id=p.indicator_id and o.period_fy=p.period_fy and o.superseded_by is null
      and o.review_state <> 'withdrawn' and o.disclosure_status not in ('not_disclosed','not_applicable')))
select 'HELD', case when agreement <> 'agree' and gate_quote is not false and gate_period is not false and gate_unit is not false then 'the two readings disagree'
                    when gate_period is false then 'year check failed'
                    when gate_unit is false then 'unit or scale'
                    when boundary_note like '%not published:%' then 'cross-check (conflict between pages or totals)'
                    when gate_quote is false then 'quote or calculation check failed' else 'other' end as reason, count(*), string_agg(ticker || ' ' || indicator_id, ', ' order by ticker, indicator_id)
from held group by 2 order by 3 desc;
select 'TOTALS', (disclosure_status not in ('not_disclosed','not_applicable')) as has_value, count(*) from v_observations_current o join (select unnest(string_to_array('BBCA,BBTN,BBNI,BMRI,BRIS,NISP,MEGA,BJTM,BDMN,AADI,BYAN,PTBA,ITMG,BUMI,INDY,GEMS,HRUM,KKGI,MBAP', ',')) t) tk on tk.t=o.ticker
where o.review_state='unreviewed' group by 2;
select 'COST', round(sum(cost_usd_est)::numeric,2) from extraction_runs where started_at::date = '2026-11-12' and prompt_version in ('p1.2','p1.3');
