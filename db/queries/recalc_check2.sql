\pset pager off
\pset format unaligned
\pset fieldsep ' | '
select 'BBNI-I02', e.run_id, r.prompt_version, e.page, e.pass_no, e.disclosed, e.value_normalised, e.agreement, e.gate_quote, e.qc_primary, e.qc_rank, e.qc_status, e.source_kind, e.created_at::date, left(e.qc_rank_reason,120)
from extractions e join extraction_runs r using (run_id) where e.ticker='BBNI' and e.indicator_id='I02' order by e.created_at, e.page, e.pass_no;
select 'NOTE', e.ticker, e.indicator_id, e.pass_no, e.value_normalised, regexp_replace(coalesce(e.boundary_note,''), '\s+', ' ', 'g')
from extractions e join extraction_runs r using (run_id)
where r.prompt_version='p1.2' and e.qc_primary and e.indicator_id='I02' and e.ticker in ('BRIS','HRUM','BYAN','AADI','BUMI','BDMN') order by 2,4;
select 'PUBAGR', e.agreement, o.review_state, count(*) from observations o join extractions e on e.extraction_id=o.extraction_id
where o.superseded_by is null and o.review_state='unreviewed' and o.disclosure_status <> 'not_disclosed' group by 2,3;
select 'G10', e.ticker, e.page, e.value_normalised, e.gate_quote, e.qc_primary from extractions e
where e.indicator_id='G10' and e.pass_no=1 and e.disclosed and e.qc_status='pending' and e.ticker in ('BBTN','BBNI','HRUM','ITMG','MBAP','BJTM','BYAN','AADI') order by 2,3;
