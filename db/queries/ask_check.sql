\pset pager off
\pset format unaligned
\pset fieldsep ' | '
select 'FT', ticker, indicator_id, coalesce(value_num::text, value_bool::text, left(value_text,20), ''), review_state, disclosure_status, round(score::numeric,3) from search_observations('KKGI female employees', 'KKGI', 5);
select 'FT2', ticker, indicator_id, coalesce(value_num::text, value_bool::text, left(value_text,20), ''), review_state, round(score::numeric,3) from search_observations('total employees', null, 8);
select 'EMB', review_state, count(*) total, count(embedding) embedded from observations where superseded_by is null and is_sample=false and review_state <> 'withdrawn' group by 2;
