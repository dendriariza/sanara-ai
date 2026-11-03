"""Push reference data (issuers, indicators, methodology versions) from /data/seed into Postgres.
Run once after applying db/001_schema.sql and db/002_rls.sql; safe to re-run (upserts).

  export DATABASE_URL=...
  python3 -I pipeline/seed_reference.py
"""
import json, os, sys
import psycopg

HERE = os.path.dirname(__file__)
SEED = os.path.join(HERE, "..", "data", "seed")

def J(name):
    with open(os.path.join(SEED, f"{name}.json"), encoding="utf-8") as f:
        return json.load(f)

def main():
    url = os.environ.get("DATABASE_URL") or sys.exit("DATABASE_URL not set")
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        for i in J("issuers"):
            cur.execute("""
              insert into issuers (ticker, name, former_name, sector_idx, subsector_idx, is_soe, universe_tag, coverage_status, coverage_since)
              values (%(ticker)s, %(name)s, %(former_name)s, %(sector_idx)s, %(subsector_idx)s, %(is_soe)s, %(universe_tag)s, %(coverage_status)s, %(coverage_since)s)
              on conflict (ticker) do update set name=excluded.name, former_name=excluded.former_name,
                sector_idx=excluded.sector_idx, subsector_idx=excluded.subsector_idx, is_soe=excluded.is_soe,
                universe_tag=excluded.universe_tag, updated_at=now()
            """, i)
        for n in J("indicators"):
            cur.execute("""
              insert into indicators (indicator_id, label, pillar, unit_default, value_type, gri, ojk_pojk51, ojk_pspk, sasb, tcfd, issb, definition, sort_order)
              values (%(indicator_id)s, %(label)s, %(pillar)s, %(unit_default)s, %(value_type)s, %(gri)s, %(ojk_pojk51)s, %(ojk_pspk)s, %(sasb)s, %(tcfd)s, %(issb)s, %(definition)s, %(sort_order)s)
              on conflict (indicator_id) do update set label=excluded.label, pillar=excluded.pillar, unit_default=excluded.unit_default,
                value_type=excluded.value_type, gri=excluded.gri, ojk_pojk51=excluded.ojk_pojk51, ojk_pspk=excluded.ojk_pspk,
                sasb=excluded.sasb, tcfd=excluded.tcfd, issb=excluded.issb, definition=excluded.definition, sort_order=excluded.sort_order
            """, n)
        for m in J("methodology_versions"):
            cur.execute("""
              insert into methodology_versions (version, effective_from, summary) values (%(version)s, %(effective_from)s, %(summary)s)
              on conflict (version) do update set summary=excluded.summary, effective_from=excluded.effective_from
            """, m)
        conn.commit()
    print("reference data loaded")

if __name__ == "__main__":
    main()
