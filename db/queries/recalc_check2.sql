\pset pager off
\pset format unaligned
select 'PAGE GEMS191 ' || regexp_replace(substring(text from greatest(1, position('Total employees taking parental leave' in text) - 1300) for 1400), '\s+', ' ', 'g') from document_pages where doc_id='GEMS_SR_2025_d184d650' and page=191;
