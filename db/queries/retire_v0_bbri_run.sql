update extractions set qc_status='rejected', qc_by='pipeline', qc_at=now(), qc_reason_code='other', qc_primary=false,
       qc_note='pipeline v0 run stopped at 88% (API credit); re-extracted with pipeline v1 (p1.0)'
 where run_id='run_20261107T000926_2ac2fb' and qc_status='pending';
select count(*) from extractions where run_id='run_20261107T000926_2ac2fb' and qc_status='rejected';
