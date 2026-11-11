-- 018: machine-read rows may be published before human review, clearly flagged.
--   reviewed    a reviewer approved or corrected the row (everything published before this migration)
--   unreviewed  the pipeline's top candidate, passed the mechanical checks, no human has looked at it
--   withdrawn   an unreviewed row a reviewer later rejected or replaced; never shown
alter table observations add column if not exists review_state text not null default 'reviewed';
do $$ begin
  alter table observations add constraint observations_review_state_chk check (review_state in ('reviewed','unreviewed','withdrawn'));
exception when duplicate_object then null; end $$;
create index if not exists observations_review_state_idx on observations (review_state) where review_state <> 'reviewed';

create or replace view v_observations_current as
  select * from observations where superseded_by is null and review_state <> 'withdrawn';

drop policy if exists "public read observations" on observations;
create policy "public read observations" on observations for select
  using (superseded_by is null and is_sample = false and review_state <> 'withdrawn');

-- Sanara.AI answers from reviewed rows only.
drop function if exists public.search_observations(text, text, int);
create function public.search_observations(q text, p_ticker text default null, k int default 12)
returns table (obs_id uuid, ticker text, indicator_id text, label text, period_fy int, value_num numeric, value_text text, value_bool boolean,
               unit text, doc_id text, page int, quote text, scope_note text, disclosure_status text, score float)
language sql stable security invoker set search_path = public as $$
  with query as (select websearch_to_tsquery('simple', q) as tq,
                        to_tsquery('simple', array_to_string(array(select lexeme || ':*' from unnest(to_tsvector('simple', q))), ' | ')) as tq_any)
  select o.obs_id, o.ticker, o.indicator_id, ind.label, o.period_fy, o.value_num, o.value_text, o.value_bool, o.unit, o.doc_id, o.page,
         o.quote, o.scope_note, o.disclosure_status,
         (ts_rank(o.tsv, query.tq) * 2 + ts_rank(o.tsv, query.tq_any))::float as score
  from observations o join indicators ind using (indicator_id), query
  where o.superseded_by is null and o.is_sample = false and o.review_state = 'reviewed'
    and (p_ticker is null or o.ticker = p_ticker)
    and (o.tsv @@ query.tq or o.tsv @@ query.tq_any)
  order by score desc
  limit k
$$;

drop function if exists public.match_observations(extensions.vector, text, int);
create function public.match_observations(query_embedding extensions.vector(1024), p_ticker text default null, k int default 12)
returns table (obs_id uuid, ticker text, indicator_id text, label text, period_fy int, value_num numeric, value_text text, value_bool boolean,
               unit text, doc_id text, page int, quote text, scope_note text, disclosure_status text, score float)
language sql stable security invoker set search_path = public, extensions as $$
  select o.obs_id, o.ticker, o.indicator_id, ind.label, o.period_fy, o.value_num, o.value_text, o.value_bool, o.unit, o.doc_id, o.page,
         o.quote, o.scope_note, o.disclosure_status, 1 - (o.embedding <=> query_embedding) as score
  from observations o join indicators ind using (indicator_id)
  where o.superseded_by is null and o.is_sample = false and o.review_state = 'reviewed' and o.embedding is not null
    and (p_ticker is null or o.ticker = p_ticker)
  order by o.embedding <=> query_embedding
  limit k
$$;
grant execute on function public.match_observations, public.search_observations to anon, authenticated;
grant select on v_observations_current to anon, authenticated;
