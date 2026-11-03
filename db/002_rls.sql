-- Row-level security. Public (anon) can read reference data, current non-sample observations,
-- and published assessments. Writes go through service role (pipeline) or role-gated policies.

alter table issuers             enable row level security;
alter table documents           enable row level security;
alter table indicators          enable row level security;
alter table observations        enable row level security;
alter table commitments         enable row level security;
alter table methodology_versions enable row level security;
alter table assessments         enable row level security;
alter table profiles            enable row level security;
alter table api_keys            enable row level security;
alter table audit_log           enable row level security;

drop policy if exists "public read issuers" on issuers;
create policy "public read issuers" on issuers      for select using (true);
drop policy if exists "public read documents" on documents;
create policy "public read documents" on documents    for select using (true);
drop policy if exists "public read indicators" on indicators;
create policy "public read indicators" on indicators   for select using (true);
drop policy if exists "public read methodology" on methodology_versions;
create policy "public read methodology" on methodology_versions for select using (true);
drop policy if exists "public read observations" on observations;
create policy "public read observations" on observations for select
  using (superseded_by is null and is_sample = false);
drop policy if exists "public read commitments" on commitments;
create policy "public read commitments" on commitments  for select
  using (superseded_by is null and is_sample = false);
drop policy if exists "public read published assessments" on assessments;
create policy "public read published assessments" on assessments for select
  using (status = 'published');

-- Analysts/admins see everything (drafts, superseded rows, samples)
drop policy if exists "staff read all observations" on observations;
create policy "staff read all observations" on observations for select
  using (exists (select 1 from profiles p where p.user_id = auth.uid() and p.role in ('admin','analyst')));
drop policy if exists "staff read all assessments" on assessments;
create policy "staff read all assessments" on assessments  for select
  using (exists (select 1 from profiles p where p.user_id = auth.uid() and p.role in ('admin','analyst')));

-- Contributors can insert observations tagged with their own id; they cannot update or delete.
drop policy if exists "contributor insert observations" on observations;
create policy "contributor insert observations" on observations for insert
  with check (
    contributor_id = auth.uid()
    and extraction_method = 'partner'
    and exists (select 1 from profiles p where p.user_id = auth.uid() and p.role in ('contributor','analyst','admin'))
  );

drop policy if exists "own profile" on profiles;
create policy "own profile" on profiles for select using (user_id = auth.uid());
drop policy if exists "own keys" on api_keys;
create policy "own keys" on api_keys for select using (user_id = auth.uid());
