update extraction_runs set status = 'failed', finished_at = now(),
       notes = coalesce(notes || ' · ', '') || 'cancelled 2026-11-12 ~06:23 UTC while queued behind the page-embedding step; ITMG/BUMI re-run as run_20261112T061703_dfa021'
 where run_id = 'run_20261112T061303_55f98e' and status = 'running';
