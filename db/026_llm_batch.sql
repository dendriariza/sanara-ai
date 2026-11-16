-- Message Batches support for the extraction pipelines (pipeline/llm.py).
-- llm_batches: batches sent and not yet collected, so a run that is stopped and started again waits for them instead of resending.
-- llm_batch_results: each answered request, keyed by a hash of the exact request; a re-run with the same request reuses it at no cost.
-- Staff-only: row level security on with no policies, so the publishable key cannot read them.

create table if not exists llm_batches (
  batch_id     text primary key,
  label        text,
  keys         text[] not null,
  status       text not null default 'submitted',   -- submitted | collected
  submitted_at timestamptz not null default now(),
  collected_at timestamptz
);
create index if not exists llm_batches_open on llm_batches (status) where status = 'submitted';

create table if not exists llm_batch_results (
  key        text primary key,
  model      text,
  result     jsonb not null,                         -- {"content": [...], "stop_reason": ..., "usage": {...}}
  created_at timestamptz not null default now()
);

alter table llm_batches enable row level security;
alter table llm_batch_results enable row level security;
