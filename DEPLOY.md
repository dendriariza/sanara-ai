# Deploying SANARA Intelligence to sanara.ai

Stack: Next.js 15 (App Router) on Vercel · Postgres + Auth + Storage on Supabase · Python loader for the extraction pipeline.
Expected run cost at launch: Supabase Pro ($25/mo) + Vercel Hobby/Pro ($0–20/mo). No other services.

## 0. Local check (5 min)

```bash
npm install
npm run demo:build        # static demo with seed data -> ./out
npx serve out             # or: python3 -m http.server 3000 --directory out
```

## 1. Supabase (15 min)

1. Create a project (region: Singapore `ap-southeast-1` — closest to IDX users; or `us-east-1` if the first users are in New York).
2. SQL Editor → run `db/001_schema.sql`, then `db/002_rls.sql`.
3. Storage → create a private bucket `source-docs` for the annual/sustainability report PDFs. `documents.storage_path` points into it.
4. Project Settings → API: copy the project URL, the `anon` key and the `service_role` key.
5. Project Settings → Database: copy the connection string (URI). Use the **session pooler** string for the loader.
6. Load reference data (issuer universe, indicator taxonomy, methodology version):
   ```bash
   pip install "psycopg[binary]"
   export DATABASE_URL='postgresql://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres'
   python3 -I pipeline/seed_reference.py
   ```
7. Load extraction output when ready (see `pipeline/load.py` header for the CSV columns):
   ```bash
   python3 -I pipeline/load.py --documents documents.csv --observations observations.csv
   ```
   Rows without doc_id + page + quote are rejected and printed to stderr — fix them in the pipeline, not here.

## 1b. Phase 1 — document ingest (after step 1)

Run `db/004_document_pages.sql` in the SQL editor. Then, on any machine with the report PDFs:

```bash
pip install -r pipeline/requirements.txt
export DATABASE_URL='postgresql://...'                   # session pooler URI
export SUPABASE_URL='https://<ref>.supabase.co'
export SUPABASE_SECRET_KEY='sb_secret_...'
python3 -I pipeline/ingest.py --dir ~/reports            # files named TICKER_TYPE_FY.pdf, e.g. ADRO_SR_2024.pdf
```

Each PDF is hashed, uploaded to the private `source-docs` bucket, and split into `document_pages` rows.
Seed placeholder document rows are retired automatically once the real file for that ticker/type/FY lands.

## 2. GitHub (5 min)

Private repo `sanara-indonesia/sanara-ai` (or under your own account). Commit everything except what `.gitignore` excludes. **Never commit `.env`.**

## 3. Vercel (10 min)

1. New Project → import the repo. Framework preset: Next.js. Build command `npm run build` (not `demo:build`).
2. Environment variables (Production + Preview):
   | Name | Value |
   |---|---|
   | `DATA_PROVIDER` | `supabase` |
   | `NEXT_PUBLIC_SUPABASE_URL` | from step 1.4 |
   | `NEXT_PUBLIC_SUPABASE_ANON_KEY` | from step 1.4 |
   | `SUPABASE_SERVICE_ROLE_KEY` | from step 1.4 — server-side only; Next never ships it to the browser because it has no `NEXT_PUBLIC_` prefix |
3. Deploy. Pages are statically generated at build; to refresh after loading new data, trigger a redeploy (Vercel → Deployments → Redeploy) or add a Deploy Hook and call it at the end of `load.py`.

## 4. Domain (10 min + DNS propagation)

1. Vercel → Project → Settings → Domains → add `sanara.ai` and `www.sanara.ai` (redirect www → apex).
2. At your registrar: `A` record `@` → `76.76.21.21`; `CNAME` `www` → `cname.vercel-dns.com`. Vercel shows the exact values to use — follow those if they differ.
3. TLS is automatic once DNS resolves.

## 4b. Authentication (step 2)

1. SQL editor: run `db/006_auth.sql` (profile auto-creation, admin policy, role-change audit).
2. Supabase → Authentication → URL Configuration: Site URL `https://sanara-ai.vercel.app`; Redirect URLs add
   `https://sanara-ai.vercel.app/auth/callback` (and the sanara.ai equivalent when the domain is live).
3. Authentication → Providers → Email: enabled, Confirm email on (magic links are the only sign-in method).
4. Authentication → Users → Add user → invite yourself and each reviewer by email.
5. Table Editor → `profiles` → set `role` = `admin` (you) / `analyst` (reviewers). Everyone else stays `viewer`.
6. Test: `/admin` signed out → `/login`; signed in as analyst/admin → workbench; signed in as viewer → 403.

Built-in email sending is rate-limited (a few per hour). Before opening sign-in to outsiders, add an SMTP provider
under Authentication → SMTP Settings (Resend free tier works).

## 5. Before inviting a data partner

- Create their user in Supabase Auth, insert a `profiles` row with `role='contributor'` and `org='<partner>'`.
- Issue an API key: generate a random secret, store `sha256(secret)` in `api_keys.key_hash`, give them the secret once. The contributor write endpoint (next milestone) validates the hash and inserts with `extraction_method='partner'` and their `contributor_id`.
- They never get the database connection string.

## Milestones after this deploy

1. Replace SAMPLE rows with pipeline output for the 8 tickers; publish first NR→tier assessments where the evidence threshold is met.
2. `/api/v1/observations` read endpoint (JSON) for subscribers; contributor POST endpoint.
3. Supabase Auth login + analyst screens (draft assessments, review/publish, supersede with reason).
4. PDF source viewer: click a source line → open the page in the stored PDF.
