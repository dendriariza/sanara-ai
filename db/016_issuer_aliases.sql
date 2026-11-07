-- 016: short names people use for issuers ("BRI", "Mandiri", "Telkom"). Matched as whole words by Sanara.AI. Idempotent.
alter table issuers add column if not exists aliases text[] not null default '{}';

update issuers set aliases = v.a from (values
  ('BBRI', array['BRI','Bank BRI','Bank Rakyat']),
  ('BMRI', array['Mandiri','Bank Mandiri']),
  ('BBNI', array['BNI','Bank BNI','Bank Negara']),
  ('BBCA', array['BCA','Bank BCA','Bank Central Asia']),
  ('BBTN', array['BTN','Bank BTN','Bank Tabungan Negara']),
  ('BRIS', array['BSI','Bank Syariah Indonesia']),
  ('TLKM', array['Telkom','Telkom Indonesia']),
  ('ASII', array['Astra']),
  ('ADRO', array['Adaro','Alamtri']),
  ('ADMR', array['Adaro Minerals','AMI']),
  ('PTBA', array['Bukit Asam']),
  ('ANTM', array['Antam','Aneka Tambang']),
  ('INCO', array['Vale','Vale Indonesia']),
  ('UNVR', array['Unilever']),
  ('ICBP', array['Indofood CBP']),
  ('INDF', array['Indofood']),
  ('PGAS', array['PGN','Perusahaan Gas Negara']),
  ('SMGR', array['Semen Indonesia','SIG']),
  ('GOTO', array['GoTo','Gojek','Tokopedia']),
  ('MDKA', array['Merdeka','Merdeka Copper Gold']),
  ('MEDC', array['Medco']),
  ('ISAT', array['Indosat','Indosat Ooredoo'])
) as v(t, a) where issuers.ticker = v.t;
