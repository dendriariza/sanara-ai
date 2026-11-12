-- Coal pilot issuers. Tagged COAL-PILOT (not GJ-PILOT), so they stay off the public bank pages for now.
insert into issuers (ticker, name, sector_idx, subsector_idx, is_soe, universe_tag, coverage_status) values
  ('AADI', 'PT Adaro Andalan Indonesia Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress'),
  ('BYAN', 'PT Bayan Resources Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress'),
  ('PTBA', 'PT Bukit Asam Tbk', 'Energy', 'Coal', true, array['COAL-PILOT'], 'in_progress'),
  ('ITMG', 'PT Indo Tambangraya Megah Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress'),
  ('BUMI', 'PT Bumi Resources Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress')
on conflict (ticker) do update set universe_tag = (select array(select distinct unnest(issuers.universe_tag || excluded.universe_tag)));
select ticker, name, universe_tag from issuers where ticker in ('AADI','BYAN','PTBA','ITMG','BUMI','BMRI') order by 1;
