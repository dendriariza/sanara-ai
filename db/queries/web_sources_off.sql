update issuer_web_sources set active = false where active;
select count(*) filter (where active) as active, count(*) as total from issuer_web_sources;
