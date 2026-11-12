\pset pager off
\pset format unaligned
select 'PAGE GEMS191 ' || regexp_replace(substring(text from greatest(1, position('taking parental leave' in text) - 500) for 1100), '\s+', ' ', 'g') from document_pages where doc_id='GEMS_SR_2025_d184d650' and page=191;
select 'PAGE HRUM97 ' || regexp_replace(substring(text from greatest(1, position('Average Training Hours per Employee' in text) - 600) for 1300), '\s+', ' ', 'g') from document_pages where doc_id='HRUM_SR_2025_6b4fa9e9' and page=97;
