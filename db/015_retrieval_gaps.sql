-- 015: retrieval knows about confirmed gaps and datapoint labels. Idempotent.

create or replace function public.observation_search_text(o observations) returns text
language sql stable set search_path = public as $$
  select concat_ws(' | ',
    o.ticker, i.name, i.former_name, i.sector_idx,
    ind.indicator_id, ind.label, ind.label_id, ind.theme, ind.scope, ind.definition,
    array_to_string(ind.keywords_en, ' '), array_to_string(ind.keywords_id, ' '),
    'FY' || o.period_fy, coalesce(o.value_num::text, o.value_text, o.value_bool::text), o.unit,
    case o.disclosure_status when 'not_disclosed' then 'not disclosed tidak diungkapkan gap'
                             when 'not_applicable' then 'not applicable' else null end,
    o.scope_note, o.quote)
  from issuers i, indicators ind where i.ticker = o.ticker and ind.indicator_id = o.indicator_id
$$;

drop trigger if exists observations_search_text on observations;
create trigger observations_search_text
  before insert or update of value_num, value_text, value_bool, unit, quote, scope_note, indicator_id, ticker, disclosure_status
  on observations for each row execute procedure public.observations_fill_search_text();

update observations o set search_text = public.observation_search_text(o), embedding = null, embedded_at = null;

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
  where o.superseded_by is null and o.is_sample = false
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
  where o.superseded_by is null and o.is_sample = false and o.embedding is not null
    and (p_ticker is null or o.ticker = p_ticker)
  order by o.embedding <=> query_embedding
  limit k
$$;

grant execute on function public.match_observations, public.search_observations to anon, authenticated;
