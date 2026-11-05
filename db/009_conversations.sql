-- Step 5: Sanara.AI chat log + per-user daily limit. Idempotent.
create table if not exists conversations (
  conv_id        uuid primary key default gen_random_uuid(),
  user_id        uuid not null,
  role           text not null,
  question       text not null,
  ticker         text,
  method         text,                            -- vector | fulltext
  evidence_ids   uuid[] not null default '{}',    -- observations handed to the model
  page_refs      jsonb,                           -- staff only: [{doc_id,page}]
  answer         text,                            -- as shown to the user (after validation)
  raw_answer     text,                            -- as returned by the model (before validation)
  citations_ok   int,                             -- valid [En] tags in the answer
  citations_bad  int,                             -- tags that did not exist in the evidence (stripped)
  refused        boolean not null default false,
  model          text,
  input_tokens   int,
  output_tokens  int,
  latency_ms     int,
  created_at     timestamptz not null default now()
);
create index if not exists conversations_user_day on conversations (user_id, created_at);

alter table conversations enable row level security;
drop policy if exists "own conversations" on conversations;
create policy "own conversations" on conversations for select using (user_id = auth.uid());
drop policy if exists "staff read conversations" on conversations;
create policy "staff read conversations" on conversations for select using (public.app_role() in ('analyst','admin'));
-- inserts happen server-side with the service key

create or replace function public.questions_today(p_user uuid) returns int
language sql stable security definer set search_path = public as $$
  select count(*)::int from conversations where user_id = p_user and created_at >= date_trunc('day', now())
$$;
