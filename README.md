# SANARA Intelligence

Investor-side sustainability-disclosure analytics for Indonesian listed issuers. A project of SANARA Indonesia (New York). Target domain: sanara.ai.

The product is provenance: every indicator value is tied to a document, page and verbatim quote; every tier is tied to a methodology version and the observations it rests on. The platform rates disclosure quality, not corporate virtue, and is paid for by users of the analysis, never by issuers.

## Layout

```
app/                 Next.js App Router pages (coverage, issuer, indicators, methodology, governance)
components/Chrome.tsx  top bar, footer, status/tier badges
app/globals.css      design tokens — the only place colour and type are defined
lib/types.ts         shared types (mirror of the schema)
lib/data/            DataProvider: seed (JSON, demo) | supabase (production)
data/seed/           issuer universe (LQ45), indicator taxonomy v0.1, SAMPLE observations
db/                  001_schema.sql (point-in-time model), 002_rls.sql (row-level security)
pipeline/            make_seed.py, seed_reference.py, load.py (extraction output -> Postgres), prep_publish.sh
DEPLOY.md            Supabase + Vercel + domain, step by step
```

## Run

```bash
npm install
npm run demo:build && npx serve out     # demo, seed data, no database
cp .env.example .env.local              # then DATA_PROVIDER=supabase + keys
npm run dev                             # production data model, local dev
```

## Data rules (enforced by schema + loader)

- No observation without `doc_id`, `page`, `quote`.
- Nothing is overwritten. Changed values insert a new row and set `superseded_by` on the old one, with a reason.
- `is_sample=true` rows are demo placeholders; production RLS hides them and the loader deletes them once real rows land for that ticker.
- Assessments are per layer, per methodology version. NR (not rated) is a statement about SANARA's evidence, not about the issuer.
- Partner rows share the table but carry `source_org` and `contributor_id`; they are never merged with SANARA rows.

## Design register

Financial research publisher / data terminal: Newsreader (body), Archivo (UI), JetBrains Mono (numbers, tickers, codes), white paper, hairline rules, one red-brown accent. Tables over cards; no gradients, shadows or hero sections. Change tokens in `app/globals.css`; nothing else hardcodes style.
