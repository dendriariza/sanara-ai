update extraction_runs set status = 'failed', finished_at = now(),
       notes = coalesce(notes || ' · ', '') || 'stopped: Anthropic API credit balance exhausted at 2026-11-07 01:02 UTC (284 of 324 pairs extracted)'
 where run_id = 'run_20261107T000926_2ac2fb' and status = 'running';
