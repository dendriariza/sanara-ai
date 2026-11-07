# Known issues

- 2026-11-07 · Recall miss (report pipeline): green-jobs content for BBRI exists in the FY2025 SR (per Dendri) but the
  v1 extraction returned gaps for G05–G09/G15/G16. Page not yet identified. Investigate keyword filter (green jobs terms,
  synonyms) and triage confirmation for that page; then add the page as a gold row.
- 2026-11-07 · Tier 2 website pass paused (web-ingest workflow disabled, issuer_web_sources inactive). Code kept:
  pipeline/ingest_web.py, finalize/qc tier handling. Re-enable with `gh workflow enable web-ingest.yml` and set sources active.
