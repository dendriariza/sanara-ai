-- 019: cleaner page text for the model (English kept on bilingual pages; page numbers and running headers removed).
-- document_pages.text stays the raw text: the quote check and reviewers keep using it.
alter table document_pages add column if not exists text_clean text;
alter table document_pages add column if not exists clean_mode text;   -- split | single | raw
