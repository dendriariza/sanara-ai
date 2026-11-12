-- 021: company financials (Yahoo Finance, attributed) readable on the public site.
drop policy if exists "public read financials" on company_financials;
create policy "public read financials" on company_financials for select using (true);
grant select on company_financials to anon, authenticated;
