update issuer_web_sources set active=false where ticker='BBRI' and url in ('https://bri.co.id/sustainability','https://bri.co.id/');
insert into issuer_web_sources (ticker, url, kind) values
  ('BBRI','https://bri.co.id/web/guest/tentang-bri','seed'),
  ('BBRI','https://bri.co.id/web/guest/tentang-kami','seed'),
  ('BBRI','https://bri.co.id/web/guest/keberlanjutan','sustainability'),
  ('BBRI','https://bri.co.id/web/guest/sustainability','sustainability'),
  ('BBRI','https://bri.co.id/web/guest/berita','news'),
  ('BBRI','https://e-recruitment.bri.co.id/','careers')
on conflict do nothing;
select url, kind, active from issuer_web_sources where ticker='BBRI';
