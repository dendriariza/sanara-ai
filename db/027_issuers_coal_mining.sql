-- Coal producers and mining contractors added for the Workers and Green Jobs coverage.
-- Existing rows are left as they are.
insert into issuers (ticker, name, former_name, sector_idx, subsector_idx, is_soe, universe_tag, coverage_status, coverage_since) values
  ('PTRO', 'PT Petrosea Tbk', null, 'Energy', 'Coal', false, array[]::text[], 'in_progress', '2026-12-02'),
  ('ABMM', 'PT ABM Investama Tbk', null, 'Energy', 'Coal', false, array[]::text[], 'in_progress', '2026-12-02'),
  ('BSSR', 'PT Baramulti Suksessarana Tbk', null, 'Energy', 'Coal', false, array[]::text[], 'in_progress', '2026-12-02'),
  ('DEWA', 'PT Darma Henwa Tbk', null, 'Energy', 'Coal', false, array[]::text[], 'in_progress', '2026-12-02'),
  ('MYOH', 'PT Samindo Resources Tbk', null, 'Energy', 'Coal', false, array[]::text[], 'in_progress', '2026-12-02'),
  ('CUAN', 'PT Petrindo Jaya Kreasi Tbk', null, 'Energy', 'Coal', false, array[]::text[], 'in_progress', '2026-12-02'),
  ('TOBA', 'PT TBS Energi Utama Tbk', null, 'Energy', 'Coal', false, array[]::text[], 'in_progress', '2026-12-02'),
  ('DSSA', 'PT Dian Swastatika Sentosa Tbk', null, 'Energy', 'Coal', false, array[]::text[], 'in_progress', '2026-12-02'),
  ('MCOL', 'PT Prima Andalan Mandiri Tbk', null, 'Energy', 'Coal', false, array[]::text[], 'in_progress', '2026-12-02'),
  ('SMMT', 'PT Golden Eagle Energy Tbk', null, 'Energy', 'Coal', false, array[]::text[], 'in_progress', '2026-12-02'),
  ('ARII', 'PT Atlas Resources Tbk', null, 'Energy', 'Coal', false, array[]::text[], 'in_progress', '2026-12-02')
on conflict (ticker) do nothing;
