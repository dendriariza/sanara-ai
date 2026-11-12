-- 023: table view of a page (words kept in place on a character grid), built after the language filter, only for pages with table rows.
-- Extraction reads it next to text_clean; the year-column check and the quote check use it.
alter table document_pages add column if not exists text_layout text;
