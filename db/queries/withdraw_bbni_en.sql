update extractions set qc_status='rejected', qc_by='pipeline', qc_at=now(), qc_reason_code='other', qc_primary=false,
       qc_note='withdrawn: English-edition run with low recall (11 values / 39 gaps); re-extracted from Indonesian edition'
 where doc_id='BBNI_SR_2025_5019e06f' and qc_status='pending';
select count(*) as withdrawn from extractions where doc_id='BBNI_SR_2025_5019e06f' and qc_status='rejected';
