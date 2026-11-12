-- 022: full statements from the source (income statement, balance sheet, cash flow). item = 'IS:<label>' etc.
alter table company_financials add column if not exists statement text;   -- IS | BS | CF | null for summary items
