-- Read-only: numeric primary rows (one per datapoint) for the reports being audited, newest run per document.
\pset format unaligned
\pset fieldsep '\t'
\pset tuples_only on
with latest as (
  select distinct on (e.doc_id) e.doc_id, e.run_id from extractions e
  where e.ticker in ('BBNI','BMRI','AADI','BYAN','BBRI') and e.source_kind='page' and e.qc_primary
  order by e.doc_id, e.created_at desc)
select 'ROW', e.ticker, e.doc_id, e.indicator_id, e.page, i.value_type, coalesce(e.value_num::text,''), coalesce(e.value_normalised::text,''),
       coalesce(e.unit_as_printed,''), coalesce(e.multiplier_as_printed,''), coalesce(e.period_as_printed,''),
       coalesce(e.gate_quote::text,''), coalesce(e.gate_period::text,''), coalesce(e.qc_status,''),
       coalesce(e.qc_corrected_num::text,''), regexp_replace(coalesce(e.quote,''), '\s+', ' ', 'g')
from extractions e join latest l using (doc_id, run_id) join indicators i using (indicator_id)
where e.qc_primary and e.pass_no = 1 and e.source_kind = 'page' and e.disclosed and i.value_type = 'numeric'
order by e.ticker, e.indicator_id;
