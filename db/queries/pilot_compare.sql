\pset pager off
\pset format unaligned
\pset fieldsep ' | '
-- pilot rows never appear in a QC export or on the site until the run is finalized
update extractions e set qc_primary=false from extraction_runs r where r.run_id=e.run_id and r.prompt_version='p1.3' and r.notes like 'triage+extract%' and e.qc_primary is null;
with pilot as (
  select e.ticker, e.indicator_id, e.page, e.pair_id,
         max(case when pass_no=1 and disclosed then coalesce(value_normalised::text, value_bool::text, left(value_text,25)) end) v1,
         max(case when pass_no=2 and disclosed then coalesce(value_normalised::text, value_bool::text, left(value_text,25)) end) v2,
         bool_or(case when pass_no=1 then gate_quote end) gq1, bool_or(case when pass_no=1 then gate_period end) gp1, bool_or(case when pass_no=1 then gate_unit end) gu1,
         bool_or(case when pass_no=2 then gate_quote end) gq2, bool_or(case when pass_no=2 then gate_period end) gp2,
         max(agreement) agr,
         max(case when pass_no=1 then raw_json::jsonb->>'year_check' end) yc1, max(case when pass_no=2 then raw_json::jsonb->>'quote_check' end) qc2,
         max(case when pass_no=1 then left(regexp_replace(coalesce(quote,''),'\s+',' ','g'),90) end) q1
  from extractions e join extraction_runs r using (run_id)
  where r.prompt_version='p1.3' and e.source_kind='page' group by 1,2,3,4 having bool_or(disclosed)),
cur as (select ticker, indicator_id, coalesce(value_num::text, value_bool::text, left(value_text,25)) v, page, disclosure_status from v_observations_current)
select 'P', p.ticker, p.indicator_id, p.page, coalesce(p.v1,'-') v1, coalesce(p.v2,'-') v2, p.agr, p.gq1, p.gp1, p.gu1, p.gq2, p.gp2, coalesce(p.yc1,''), coalesce(p.qc2,''),
       coalesce(c.v, case when c.disclosure_status='not_disclosed' then 'NOT FOUND' else 'held/none' end) as site_now, coalesce(c.page::text,''), p.q1
from pilot p left join cur c on c.ticker=p.ticker and c.indicator_id=p.indicator_id
order by p.ticker, p.indicator_id, p.page;
select 'RUN', run_id, doc_ids, n_pages_extracted, n_calls, input_tokens, output_tokens, round(cost_usd_est::numeric,2) from extraction_runs where prompt_version='p1.3' order by started_at;
