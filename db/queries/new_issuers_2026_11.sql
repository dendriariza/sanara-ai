-- Expansion to 15 banks and 15 coal companies. Banks are tagged GJ-PILOT (shown on the public pages as Not reviewed);
-- coal companies COAL-PILOT (internal for now).
insert into issuers (ticker, name, sector_idx, subsector_idx, is_soe, universe_tag, coverage_status, aliases) values
  ('BRIS', 'PT Bank Syariah Indonesia Tbk', 'Financials', 'Banks', true, array['GJ-PILOT'], 'in_progress', array['BSI','Bank Syariah Indonesia']),
  ('BNGA', 'PT Bank CIMB Niaga Tbk', 'Financials', 'Banks', false, array['GJ-PILOT'], 'in_progress', array['CIMB Niaga','CIMB']),
  ('NISP', 'PT Bank OCBC NISP Tbk', 'Financials', 'Banks', false, array['GJ-PILOT'], 'in_progress', array['OCBC NISP','OCBC']),
  ('BDMN', 'PT Bank Danamon Indonesia Tbk', 'Financials', 'Banks', false, array['GJ-PILOT'], 'in_progress', array['Danamon']),
  ('PNBN', 'PT Bank Pan Indonesia Tbk', 'Financials', 'Banks', false, array['GJ-PILOT'], 'in_progress', array['Panin','Panin Bank']),
  ('MEGA', 'PT Bank Mega Tbk', 'Financials', 'Banks', false, array['GJ-PILOT'], 'in_progress', array['Bank Mega']),
  ('BJBR', 'PT Bank Pembangunan Daerah Jawa Barat dan Banten Tbk', 'Financials', 'Banks', false, array['GJ-PILOT'], 'in_progress', array['bank bjb','BJB']),
  ('BJTM', 'PT Bank Pembangunan Daerah Jawa Timur Tbk', 'Financials', 'Banks', false, array['GJ-PILOT'], 'in_progress', array['Bank Jatim','Jatim']),
  ('BTPS', 'PT Bank BTPN Syariah Tbk', 'Financials', 'Banks', false, array['GJ-PILOT'], 'in_progress', array['BTPN Syariah']),
  ('BBKP', 'PT Bank KB Indonesia Tbk', 'Financials', 'Banks', false, array['GJ-PILOT'], 'in_progress', array['KB Bank','Bukopin','KB Bukopin']),
  ('INDY', 'PT Indika Energy Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress', array['Indika']),
  ('HRUM', 'PT Harum Energy Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress', array['Harum']),
  ('ABMM', 'PT ABM Investama Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress', array['ABM','ABM Investama']),
  ('GEMS', 'PT Golden Energy Mines Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress', array['Golden Energy','GEMS']),
  ('MBAP', 'PT Mitrabara Adiperdana Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress', array['Mitrabara']),
  ('TOBA', 'PT TBS Energi Utama Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress', array['TBS Energi','TBS','Toba Bara']),
  ('BSSR', 'PT Baramulti Suksessarana Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress', array['Baramulti']),
  ('KKGI', 'PT Resource Alam Indonesia Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress', array['Resource Alam']),
  ('DOID', 'PT Delta Dunia Makmur Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress', array['Delta Dunia','BUMA']),
  ('AADI', 'PT Adaro Andalan Indonesia Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress', array['Adaro Andalan','AADI']),
  ('BYAN', 'PT Bayan Resources Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress', array['Bayan']),
  ('PTBA', 'PT Bukit Asam Tbk', 'Energy', 'Coal', true, array['COAL-PILOT'], 'in_progress', array['Bukit Asam']),
  ('ITMG', 'PT Indo Tambangraya Megah Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress', array['ITM','Indo Tambangraya']),
  ('BUMI', 'PT Bumi Resources Tbk', 'Energy', 'Coal', false, array['COAL-PILOT'], 'in_progress', array['Bumi','KPC'])
on conflict (ticker) do update set
  universe_tag = (select array(select distinct unnest(issuers.universe_tag || excluded.universe_tag))),
  aliases = (select array(select distinct unnest(issuers.aliases || excluded.aliases)));
select count(*) filter (where 'GJ-PILOT' = any(universe_tag)) as banks, count(*) filter (where 'COAL-PILOT' = any(universe_tag)) as coal from issuers;
