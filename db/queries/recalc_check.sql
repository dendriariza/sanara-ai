\pset pager off
\pset format unaligned
\pset fieldsep ' | '
select e.ticker, e.indicator_id iid, e.page pg, e.value_normalised v, e.agreement agr, e.gate_quote gq, e.gate_period gp, e.gate_unit gu,
       (r.prompt_version = 'p1.2') as new, (e.raw_json::jsonb ? 'calc') as calc,
       exists (select 1 from observations o where o.ticker=e.ticker and o.indicator_id=e.indicator_id and o.period_fy=e.period_fy and o.superseded_by is null
               and o.review_state <> 'withdrawn' and o.disclosure_status not in ('not_disclosed','not_applicable')) as published,
       left(regexp_replace(coalesce(e.boundary_note,''), '\s+', ' ', 'g'), 230) note, left(regexp_replace(coalesce(e.quote,''), '\s+', ' ', 'g'), 110) quote
from extractions e join extraction_runs r using (run_id) join indicators i using (indicator_id)
where e.qc_primary and e.qc_status='pending' and e.pass_no=1 and e.source_kind='page' and e.disclosed
  and e.doc_id in (select unnest(doc_ids) from extraction_runs where prompt_version='p1.2')
  and (r.prompt_version='p1.2' or not exists (select 1 from observations o where o.ticker=e.ticker and o.indicator_id=e.indicator_id and o.period_fy=e.period_fy
        and o.superseded_by is null and o.review_state <> 'withdrawn' and o.disclosure_status not in ('not_disclosed','not_applicable')))
order by e.ticker, e.indicator_id;
