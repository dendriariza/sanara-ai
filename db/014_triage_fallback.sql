-- 014: fallback triage source; period gate not applicable to undated non-numeric statements. Idempotent.
alter table page_triage drop constraint if exists page_triage_source_check;
alter table page_triage add constraint page_triage_source_check check (source in ('keyword','model','fallback'));

-- Y/N, category and text datapoints with no printed period: the gate does not apply (NULL), it is not a failure.
update extractions e set gate_period = null
  from indicators i
 where i.indicator_id = e.indicator_id and i.value_type <> 'numeric' and e.disclosed
   and coalesce(e.period_as_printed, '') = '' and e.gate_period = false;
