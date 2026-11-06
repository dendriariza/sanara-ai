"""Import taxonomy/SANARA_Indicator_Taxonomy.xlsx into Postgres as a new taxonomy version.

  export DATABASE_URL=...
  python3 -I pipeline/taxonomy_import.py --version 0.2 --by "Dendri" [--file path.xlsx] [--notes "..."] [--dry-run]

Validation (fails the import, nothing written):
  * indicator_id unique, non-empty, matches ^[A-Z]+(\\.[A-Z0-9]+)+$
  * pillar in E/S/G/X/D/W, value_type in numeric/boolean/text/categorical, status in active/draft/retired
  * at least one keyword (id or en) for every active indicator
  * categorical indicators must list allowed values in unit_allowed
Behaviour:
  * every row (any status) is stored in indicator_versions for this version
  * indicators table is replaced with the active+draft rows of this version; retired ids are kept with status='retired'
  * the new version becomes is_current; the previous current is unset
"""
import argparse, hashlib, json, os, re, sys, datetime as dt
from openpyxl import load_workbook
import psycopg

HERE = os.path.dirname(__file__)
DEFAULT_FILE = os.path.join(HERE, "..", "taxonomy", "SANARA_Indicator_Taxonomy.xlsx")
ID_RE = re.compile(r"^[A-Z](?:[A-Z0-9]*(?:\.[A-Z0-9]+)+|[0-9]+[a-z]?)$")   # ENV.GHG.S1 or G01 / J04a
LIST_COLS = {"unit_allowed", "multiplier_words", "keywords_id", "keywords_en", "negative_keywords", "gri", "ojk_pojk51", "ojk_pspk", "tcfd", "issb"}
RENAME = {"pojk51": "ojk_pojk51", "pspk": "ojk_pspk"}


def split(v):
    if v is None: return []
    return [x.strip() for x in str(v).split("|") if x.strip()]


def read_rows(path):
    wb = load_workbook(path, data_only=True)
    ws = wb["Indicators"]
    headers = [c.value for c in ws[1]]
    rows = []
    for r in ws.iter_rows(min_row=2, values_only=True):
        if not r or not r[0]: continue
        d = {RENAME.get(h, h): v for h, v in zip(headers, r) if h}
        for k in list(d):
            if k in LIST_COLS: d[k] = split(d[k])
            elif isinstance(d[k], str): d[k] = d[k].strip()
        d["example_quotes"] = [q for q in (d.pop("example_quote_1", None), d.pop("example_quote_2", None)) if q]
        rows.append(d)
    return rows


def validate(rows):
    errs, seen = [], set()
    for d in rows:
        i = d.get("indicator_id") or ""
        if not ID_RE.match(i): errs.append(f"bad id: {i!r}")
        if i in seen: errs.append(f"duplicate id: {i}")
        seen.add(i)
        if d.get("pillar") not in ("E", "S", "G", "X", "D", "W"): errs.append(f"{i}: pillar {d.get('pillar')!r}")
        if d.get("value_type") not in ("numeric", "boolean", "text", "categorical"): errs.append(f"{i}: value_type {d.get('value_type')!r}")
        st = d.get("status") or "active"
        if st not in ("active", "draft", "retired"): errs.append(f"{i}: status {st!r}")
        if st == "active" and not (d.get("keywords_id") or d.get("keywords_en")): errs.append(f"{i}: active but no keywords")
        if d.get("value_type") == "categorical" and not d.get("unit_allowed"): errs.append(f"{i}: categorical needs allowed values in unit_allowed")
        if not d.get("label_en"): errs.append(f"{i}: label_en empty")
        if not d.get("definition"): errs.append(f"{i}: definition empty")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=DEFAULT_FILE); ap.add_argument("--version", required=True)
    ap.add_argument("--by", required=True); ap.add_argument("--notes", default=""); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    rows = read_rows(a.file)
    errs = validate(rows)
    if errs:
        print("VALIDATION FAILED — nothing imported:", file=sys.stderr)
        for e in errs: print("  -", e, file=sys.stderr)
        sys.exit(1)
    sha = hashlib.sha256(open(a.file, "rb").read()).hexdigest()
    active = [r for r in rows if (r.get("status") or "active") != "retired"]
    print(f"{len(rows)} rows read, {len(active)} active/draft, {len(rows)-len(active)} retired; sha {sha[:12]}")
    if a.dry_run:
        return

    url = os.environ.get("DATABASE_URL") or sys.exit("DATABASE_URL not set")
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        cur.execute("update taxonomy_versions set is_current = false where is_current")
        cur.execute("""insert into taxonomy_versions (version, imported_by, file_sha256, n_indicators, notes, is_current)
                       values (%s, %s, %s, %s, %s, true)""", (a.version, a.by, sha, len(active), a.notes))
        for d in rows:
            cur.execute("insert into indicator_versions (taxonomy_version, indicator_id, row_json) values (%s, %s, %s)",
                        (a.version, d["indicator_id"], json.dumps(d, default=str)))
        order = 0
        for d in rows:
            order += 10
            cur.execute("""
              insert into indicators (indicator_id, label, label_id, pillar, unit_default, value_type, gri, ojk_pojk51, ojk_pspk, sasb, tcfd, issb,
                                      definition, sort_order, taxonomy_version, unit_allowed, multiplier_words, boundary_rule, period_rule,
                                      keywords_id, keywords_en, negative_keywords, example_quotes, extraction_notes, qc_notes, status, owner,
                                      theme, scope, allowed_values, scoring_rule, typical_reference)
              values (%(indicator_id)s, %(label_en)s, %(label_id)s, %(pillar)s, %(unit_default)s, %(value_type)s, %(gri)s, %(ojk_pojk51)s, %(ojk_pspk)s, '{}', %(tcfd)s, %(issb)s,
                      %(definition)s, %(sort_order)s, %(version)s, %(unit_allowed)s, %(multiplier_words)s, %(boundary_rule)s, %(period_rule)s,
                      %(keywords_id)s, %(keywords_en)s, %(negative_keywords)s, %(example_quotes)s, %(extraction_notes)s, %(qc_notes)s, %(status)s, %(owner)s,
                      %(theme)s, %(scope)s, %(allowed_values)s, %(scoring_rule)s, %(typical_reference)s)
              on conflict (indicator_id) do update set
                label = excluded.label, label_id = excluded.label_id, pillar = excluded.pillar, unit_default = excluded.unit_default,
                value_type = excluded.value_type, gri = excluded.gri, ojk_pojk51 = excluded.ojk_pojk51, ojk_pspk = excluded.ojk_pspk,
                tcfd = excluded.tcfd, issb = excluded.issb, definition = excluded.definition, sort_order = excluded.sort_order,
                taxonomy_version = excluded.taxonomy_version, unit_allowed = excluded.unit_allowed, multiplier_words = excluded.multiplier_words,
                boundary_rule = excluded.boundary_rule, period_rule = excluded.period_rule, keywords_id = excluded.keywords_id,
                keywords_en = excluded.keywords_en, negative_keywords = excluded.negative_keywords, example_quotes = excluded.example_quotes,
                extraction_notes = excluded.extraction_notes, qc_notes = excluded.qc_notes, status = excluded.status, owner = excluded.owner,
                theme = excluded.theme, scope = excluded.scope, allowed_values = excluded.allowed_values, scoring_rule = excluded.scoring_rule,
                typical_reference = excluded.typical_reference
            """, {"theme": None, "scope": None, "allowed_values": None, "scoring_rule": None, "typical_reference": None, **d, "unit_default": (d.get("unit_allowed") or [None])[0], "sort_order": order, "version": a.version,
                  "status": d.get("status") or "active", "owner": d.get("owner")})
        # ids present in DB but absent from the workbook: mark retired, never delete
        cur.execute("update indicators set status = 'retired' where indicator_id <> all(%s) and status <> 'retired'",
                    ([d["indicator_id"] for d in rows],))
        conn.commit()
    print(f"taxonomy version {a.version} imported and set current")


if __name__ == "__main__":
    main()
