\pset pager off
\pset format unaligned
\pset fieldsep ' | '
select 'DOC', d.ticker, d.doc_id, d.page_count, (select count(*) from document_pages p where p.doc_id=d.doc_id and p.text_layout is not null) as with_view
from documents d where d.storage_path is not null and d.doc_type <> 'web_snapshot' and d.fiscal_year=2025
  and d.ticker = any(string_to_array('BBCA,BBTN,BBNI,BMRI,BRIS,NISP,MEGA,BJTM,AADI,BYAN,PTBA,ITMG,BUMI,INDY,HRUM,MBAP', ','))
  and exists (select 1 from extractions e where e.doc_id=d.doc_id and e.qc_status='pending') order by 2;
