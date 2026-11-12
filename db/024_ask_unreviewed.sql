-- 024: Sanara.AI answers from not-reviewed rows as well as reviewed ones. Each row carries its review_state so the answer can flag it.
-- Withdrawn rows stay excluded. Reviewed rows are preferred when both match (score x 1.15).
drop function if exists public.search_observations(text, text, int);
create function public.search_observations(q text, p_ticker text default null, k int default 12)
returns table (obs_id uuid, ticker text, indicator_id text, label text, period_fy int, value_num numeric, value_text text, value_bool boolean,
               unit text, doc_id text, page int, quote text, scope_note text, disclosure_status text, review_state text, score float)
language sql stable security invoker set search_path = public as $$
  with query as (select websearch_to_tsquery('simple', q) as tq,
                        to_tsquery('simple', array_to_string(array(select lexeme || ':*' from unnest(to_tsvector('simple', q))), ' | ')) as tq_any)
  select o.obs_id, o.ticker, o.indicator_id, ind.label, o.period_fy, o.value_num, o.value_text, o.value_bool, o.unit, o.doc_id, o.page,
         o.quote, o.scope_note, o.disclosure_status, o.review_state,
         ((ts_rank(o.tsv, query.tq) * 2 + ts_rank(o.tsv, query.tq_any)) * case when o.review_state = 'reviewed' then 1.15 else 1 end
            * case when o.disclosure_status = 'not_disclosed' then 0.6 else 1 end)::float as score
  from observations o join indicators ind using (indicator_id), query
  where o.superseded_by is null and o.is_sample = false and o.review_state in ('reviewed', 'unreviewed')
    and (p_ticker is null or o.ticker = p_ticker)
    and (o.tsv @@ query.tq or o.tsv @@ query.tq_any)
  order by score desc
  limit k
$$;

drop function if exists public.match_observations(extensions.vector, text, int);
create function public.match_observations(query_embedding extensions.vector(1024), p_ticker text default null, k int default 12)
returns table (obs_id uuid, ticker text, indicator_id text, label text, period_fy int, value_num numeric, value_text text, value_bool boolean,
               unit text, doc_id text, page int, quote text, scope_note text, disclosure_status text, review_state text, score float)
language sql stable security invoker set search_path = public, extensions as $$
  select o.obs_id, o.ticker, o.indicator_id, ind.label, o.period_fy, o.value_num, o.value_text, o.value_bool, o.unit, o.doc_id, o.page,
         o.quote, o.scope_note, o.disclosure_status, o.review_state, 1 - (o.embedding <=> query_embedding) as score
  from observations o join indicators ind using (indicator_id)
  where o.superseded_by is null and o.is_sample = false and o.review_state in ('reviewed', 'unreviewed') and o.embedding is not null
    and (p_ticker is null or o.ticker = p_ticker)
  order by o.embedding <=> query_embedding
  limit k
$$;
grant execute on function public.match_observations, public.search_observations to anon, authenticated;

update knowledge set body =
 'Sanara.AI answers only from observations in the SANARA database, each tied to a report page and a verbatim quote. An observation is either reviewed (approved by a reviewer) or not reviewed (read by the extraction pipeline, passed its checks, not yet confirmed by a reviewer). Sanara.AI says in the answer when a figure is not reviewed. For every fact it states, it cites the observation it rests on; citations are verified by the server after the answer is generated, and an answer that cannot be tied to an observation is replaced by a refusal. It does not compute, convert or compare figures that are not themselves in the evidence, and it does not use general knowledge about companies. If the evidence does not cover a question, it says "Not in SANARA''s evidence base". Staff users may additionally see page excerpts from the source reports, marked as unreviewed source text.'
where slug = 'how-sanara-ai-answers';
