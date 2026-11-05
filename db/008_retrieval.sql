-- Step 4: retrieval index for Sanara.AI. Idempotent.
-- Two paths, same results shape:
--   vector:   pgvector cosine similarity on embeddings (needs VOYAGE_API_KEY in pipeline + app)
--   fulltext: Postgres tsvector ('simple' config: works for Bahasa Indonesia + English without stemming errors)
-- Functions are SECURITY INVOKER: callers see only what RLS lets them see
-- (public: current, non-sample observations; staff: also page text).

create extension if not exists vector with schema extensions;

-- ---------- observations ----------
alter table observations add column if not exists search_text text;
alter table observations add column if not exists embedding extensions.vector(1024);
alter table observations add column if not exists embedded_at timestamptz;
alter table observations add column if not exists tsv tsvector
  generated always as (to_tsvector('simple', coalesce(search_text, ''))) stored;
create index if not exists observations_tsv_idx on observations using gin (tsv);
create index if not exists observations_emb_idx on observations using hnsw (embedding extensions.vector_cosine_ops);

-- search_text = everything a question might mention: issuer, indicator (en + id), year, value, unit, quote
create or replace function public.observation_search_text(o observations) returns text
language sql stable set search_path = public as $$
  select concat_ws(' | ',
    o.ticker, i.name, i.former_name, i.sector_idx,
    ind.indicator_id, ind.label, ind.label_id, array_to_string(ind.keywords_en, ' '), array_to_string(ind.keywords_id, ' '),
    'FY' || o.period_fy, coalesce(o.value_num::text, o.value_text, o.value_bool::text), o.unit, o.scope_note, o.quote)
  from issuers i, indicators ind where i.ticker = o.ticker and ind.indicator_id = o.indicator_id
$$;

create or replace function public.observations_fill_search_text() returns trigger
language plpgsql set search_path = public as $$
begin
  new.search_text := public.observation_search_text(new);
  if tg_op = 'UPDATE' and new.search_text is distinct from old.search_text then new.embedding := null; new.embedded_at := null; end if;
  return new;
end; $$;
drop trigger if exists observations_search_text on observations;
create trigger observations_search_text before insert or update of value_num, value_text, value_bool, unit, quote, scope_note, indicator_id, ticker
  on observations for each row execute procedure public.observations_fill_search_text();

update observations o set search_text = public.observation_search_text(o) where search_text is null;

-- ---------- document_pages (staff only via existing RLS) ----------
alter table document_pages add column if not exists embedding extensions.vector(1024);
alter table document_pages add column if not exists embedded_at timestamptz;
create index if not exists document_pages_emb_idx on document_pages using hnsw (embedding extensions.vector_cosine_ops);

-- ---------- retrieval functions ----------
create or replace function public.match_observations(query_embedding extensions.vector(1024), p_ticker text default null, k int default 12)
returns table (obs_id uuid, ticker text, indicator_id text, period_fy int, value_num numeric, value_text text, value_bool boolean,
               unit text, doc_id text, page int, quote text, scope_note text, score float)
language sql stable security invoker set search_path = public, extensions as $$
  select o.obs_id, o.ticker, o.indicator_id, o.period_fy, o.value_num, o.value_text, o.value_bool, o.unit, o.doc_id, o.page,
         o.quote, o.scope_note, 1 - (o.embedding <=> query_embedding) as score
  from observations o
  where o.superseded_by is null and o.is_sample = false and o.embedding is not null
    and (p_ticker is null or o.ticker = p_ticker)
  order by o.embedding <=> query_embedding
  limit k
$$;

create or replace function public.search_observations(q text, p_ticker text default null, k int default 12)
returns table (obs_id uuid, ticker text, indicator_id text, period_fy int, value_num numeric, value_text text, value_bool boolean,
               unit text, doc_id text, page int, quote text, scope_note text, score float)
language sql stable security invoker set search_path = public as $$
  with query as (select websearch_to_tsquery('simple', q) as tq,
                        to_tsquery('simple', array_to_string(array(select lexeme || ':*' from unnest(to_tsvector('simple', q))), ' | ')) as tq_any)
  select o.obs_id, o.ticker, o.indicator_id, o.period_fy, o.value_num, o.value_text, o.value_bool, o.unit, o.doc_id, o.page,
         o.quote, o.scope_note,
         (ts_rank(o.tsv, query.tq) * 2 + ts_rank(o.tsv, query.tq_any))::float as score
  from observations o, query
  where o.superseded_by is null and o.is_sample = false
    and (p_ticker is null or o.ticker = p_ticker)
    and (o.tsv @@ query.tq or o.tsv @@ query.tq_any)
  order by score desc
  limit k
$$;

create or replace function public.match_pages(query_embedding extensions.vector(1024), p_ticker text default null, k int default 6)
returns table (doc_id text, page int, ticker text, fiscal_year int, excerpt text, score float)
language sql stable security invoker set search_path = public, extensions as $$
  select p.doc_id, p.page, d.ticker, d.fiscal_year, left(p.text, 1500), 1 - (p.embedding <=> query_embedding)
  from document_pages p join documents d using (doc_id)
  where p.embedding is not null and (p_ticker is null or d.ticker = p_ticker)
  order by p.embedding <=> query_embedding limit k
$$;

create or replace function public.search_pages(q text, p_ticker text default null, k int default 6)
returns table (doc_id text, page int, ticker text, fiscal_year int, excerpt text, score float)
language sql stable security invoker set search_path = public as $$
  select p.doc_id, p.page, d.ticker, d.fiscal_year, left(p.text, 1500), ts_rank(p.tsv, websearch_to_tsquery('simple', q))::float
  from document_pages p join documents d using (doc_id)
  where p.tsv @@ websearch_to_tsquery('simple', q) and (p_ticker is null or d.ticker = p_ticker)
  order by 6 desc limit k
$$;

grant execute on function public.match_observations, public.search_observations, public.match_pages, public.search_pages to anon, authenticated;
