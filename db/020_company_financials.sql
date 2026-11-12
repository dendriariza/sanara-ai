-- 020: company financials from a secondary source (Yahoo Finance for now). Internal only: no public read policy.
create table if not exists company_financials (
  ticker        text not null references issuers(ticker),
  fiscal_year   int  not null,
  item          text not null,          -- revenue | net_income | total_assets | equity | market_cap | employees
  value         numeric,
  currency      text,
  period_end    date,
  source        text not null,          -- 'yahoo_finance'
  source_symbol text,                   -- e.g. BBRI.JK
  source_label  text,                   -- the source's own field name, e.g. 'Total Revenue'
  retrieved_at  timestamptz not null default now(),
  primary key (ticker, fiscal_year, item, source)
);
alter table company_financials enable row level security;   -- no policy = no public access; service role only
