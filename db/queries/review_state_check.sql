select ticker, review_state, disclosure_status, count(*) from v_observations_current where is_sample = false group by 1,2,3 order by 1,2,3;
