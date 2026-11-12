\pset pager off
\pset format unaligned
select 'PAGE BDMN481 ' || regexp_replace(substring(text from greatest(1, position('31.2%' in text) - 900) for 1500), '\s+', ' ', 'g') from document_pages where doc_id='BDMN_SR_2025_1520297d' and page=481;
select 'PAGE GEMS191 ' || regexp_replace(substring(text from greatest(1, position('7 3 1 21 12 17' in text) - 700) for 1300), '\s+', ' ', 'g') from document_pages where doc_id='GEMS_SR_2025_d184d650' and page=191;
select 'PAGE BYAN105 ' || regexp_replace(substring(text from greatest(1, position('Average Training Hours of Each Employee' in text) - 900) for 1400), '\s+', ' ', 'g') from document_pages where doc_id='BYAN_SR_2025_a4774b3d' and page=105;
select 'PAGE MEGA68 ' || regexp_replace(substring(text from greatest(1, position('S-01' in text) - 200) for 1200), '\s+', ' ', 'g') from document_pages where doc_id='MEGA_SR_2025_aa68e02e' and page=68;
select 'PAGE BRIS175 ' || regexp_replace(substring(text from greatest(1, position('Senior Manager' in text) - 900) for 1700), '\s+', ' ', 'g') from document_pages where doc_id='BRIS_SR_2025_b8dd071e' and page=175;
