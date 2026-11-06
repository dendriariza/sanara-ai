-- Curated SANARA knowledge (about, methodology, how-to). Written by staff, never by the model.
-- Retrieved alongside observations and cited as [K n]. Idempotent.
create table if not exists knowledge (
  slug       text primary key,
  title      text not null,
  body       text not null,
  lang       text not null default 'en',
  active     boolean not null default true,
  updated_by text,
  updated_at timestamptz not null default now(),
  tsv        tsvector generated always as (to_tsvector('simple', coalesce(title,'') || ' ' || coalesce(body,''))) stored
);
create index if not exists knowledge_tsv_idx on knowledge using gin (tsv);
alter table knowledge enable row level security;
drop policy if exists "public read knowledge" on knowledge;
create policy "public read knowledge" on knowledge for select using (active);
drop policy if exists "staff write knowledge" on knowledge;
create policy "staff write knowledge" on knowledge for all using (public.app_role() in ('analyst','admin')) with check (public.app_role() in ('analyst','admin'));

create or replace function public.search_knowledge(q text, k int default 3)
returns table (slug text, title text, body text, score float)
language sql stable security invoker set search_path = public as $$
  with query as (select to_tsquery('simple', array_to_string(array(select lexeme || ':*' from unnest(to_tsvector('simple', q))), ' | ')) as tq)
  select kn.slug, kn.title, kn.body, ts_rank(kn.tsv, query.tq)::float
  from knowledge kn, query where kn.active and kn.tsv @@ query.tq order by 4 desc limit k
$$;
grant execute on function public.search_knowledge to anon, authenticated;

insert into knowledge (slug, title, body, lang, updated_by) values
('about-sanara', 'What SANARA Intelligence is',
 'SANARA Intelligence is an investor-side analytics platform covering sustainability disclosure by Indonesian listed companies. It is a project of SANARA Indonesia, a New York-based network of Indonesian sustainability professionals with institutional backing from KJRI New York. The platform is subscriber-pays: it is paid for by users of the analysis and never by the issuers it assesses. Every value in the database is extracted from the issuer''s own annual or sustainability report, carries the page number and a verbatim quote, and is approved by a human reviewer before it is shown. SANARA Intelligence rates the quality and verifiability of disclosure; it does not rate environmental or social performance and does not give investment advice. Website: sanara.ai.',
 'en', 'seed'),
('tentang-sanara', 'Apa itu SANARA Intelligence',
 'SANARA Intelligence adalah platform analitik sisi investor yang mencakup pengungkapan keberlanjutan oleh perusahaan tercatat di Indonesia. Platform ini merupakan proyek SANARA Indonesia, jaringan profesional keberlanjutan Indonesia yang berbasis di New York dengan dukungan kelembagaan dari KJRI New York. Model bisnisnya berbayar oleh pelanggan (subscriber-pays): dibiayai oleh pengguna analisis, tidak pernah oleh emiten yang dinilai. Setiap nilai dalam basis data diekstraksi dari laporan tahunan atau laporan keberlanjutan emiten itu sendiri, disertai nomor halaman dan kutipan verbatim, dan disetujui oleh peninjau manusia sebelum ditampilkan. SANARA Intelligence menilai kualitas dan keterverifikasian pengungkapan, bukan kinerja lingkungan atau sosial, dan bukan nasihat investasi.',
 'id', 'seed'),
('methodology', 'How SANARA assesses disclosure',
 'Each issuer receives a decomposable profile with six layers, each with its own tier (A to D, or NR = not rated) and evidence trail: (1) completeness against the OJK mandate (POJK 51/2017 and SEOJK 16/2021, transitioning to PSPK 1 and 2); (2) internal consistency of the same figure across annual report, sustainability report and IDX filings; (3) assurance credibility: existence, level (reasonable or limited), standard (ISAE 3000, AA1000AS) and scope of external assurance; (4) commitment-action gap: whether stated targets are quantified, time-bound, baselined and tracked; (5) specificity: density of verifiable claims versus boilerplate; (6) TKBI taxonomy alignment: whether green or transition classification claims are evidenced against the taxonomy''s technical criteria. The overall tier is a rule-based roll-up, not a weighted average. NR means SANARA''s evidence is below threshold, not that the issuer is poor. Methodology version 0.1, effective 1 September 2026.',
 'en', 'seed'),
('how-sanara-ai-answers', 'How Sanara.AI answers questions',
 'Sanara.AI answers only from qualified observations in the SANARA database: values approved by a reviewer, each tied to a report page and a verbatim quote. For every fact it states, it cites the observation it rests on; citations are verified by the server after the answer is generated, and an answer that cannot be tied to a qualified observation is replaced by a refusal. It does not compute, convert or compare figures that are not themselves in the evidence, and it does not use general knowledge about companies. If the evidence does not cover a question, it says "Not in SANARA''s evidence base". Staff users may additionally see unreviewed page excerpts, marked as such. Each user may ask 30 questions per day.',
 'en', 'seed'),
('coverage', 'Coverage status',
 'The initial universe is the LQ45 constituent list (45 issuers). An issuer is "covered" once at least one of its reports has qualified observations; "in progress" means documents are catalogued and extraction has started; "not covered" means no documents yet. Coverage expands report by report as the QC team approves extractions. Fiscal years in scope start at FY2023. The coverage table on the home page shows the current status of every issuer in the universe.',
 'en', 'seed'),
('indicators', 'What indicators SANARA tracks',
 'The taxonomy (version 0.2) has 36 indicators across Environment, Social, Governance and cross-cutting disclosure quality. Environment: GHG Scope 1, Scope 2 (location- and market-based), Scope 3, GHG intensity, energy consumption, renewable share, water withdrawal and consumption, waste (total and hazardous B3), land rehabilitated, operations near protected areas, climate scenario analysis. Social: LTIFR (employees, contractors, combined), fatalities, women in workforce, management and board, training hours, community grievances, community investment. Governance: confirmed corruption incidents, anti-corruption training, board-level sustainability oversight, independent commissioners, ESG-linked remuneration. Cross-cutting: external assurance level and provider, net-zero and interim targets, TKBI taxonomy claim, POJK 51 statement, GRI reporting statement. Each indicator is mapped to GRI, POJK 51, PSPK, TCFD and ISSB references. The taxonomy is maintained by SANARA''s sustainability QC team and versioned.',
 'en', 'seed')
on conflict (slug) do update set title = excluded.title, body = excluded.body, lang = excluded.lang, updated_at = now();
