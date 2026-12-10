# Homework

Work agreed but parked. Nothing here is deleted: every dataset and chart gathered so far is kept, and these items are where it
gets used later. Newest decisions first within each section.

## Decided against
- Lens questions and lens chart paths: superseded by the seven-stage ladder; each lens's reading stays under its charts. A reader
  filter ("show charts for: workforce / investor") is the fallback if a guided route is needed later.

## Companies to add
- **Nickel companies** (NCKL Harita Nickel, MBMA Merdeka Battery Materials, INCO Vale Indonesia, ANTM): the chain coal miner ->
  captive coal plant -> smelter -> battery metal. Needs their 2025 sustainability reports (company sites; MBMA and NCKL links not
  found yet), then readings started from GitHub.
- **PLN subsidiaries**: PLN Nusantara Power, PLN Nusantara Renewables, PLN Indonesia Power sustainability reports, for renewable
  capacity actually built at subsidiary level.
- **PLN ESG Performance Report 2025 and Climate-related Disclosure 2025**: PLN's server cuts downloads at about 26 MB (files are
  100 MB and 84 MB). Retry from a browser at another time; the sustainability and nature reports are in the repo.
- **Foreign owners of Indonesian coal power** (China Shenhua and others): owner cards on Coal power in Indonesia with the parent
  report's Indonesia pages read.

## Checks to add
- Reserves and licence end years against the annual reports (GEM reserves, R/P, closing year). Needs the annual reports.
- **Satellite land check (branch satellite-land, PR #13; do not merge as it stands).** Built: Sentinel-2 dry-season land opened
  and greened for ITMG, GEMS, BUMI, PTBA, AADI, HRUM, BYAN (25 sites), one runner per site (about 11 min; 32 min with the current
  split), yearly cache, oil-palm mask on newly green, outlines that grow with the pit, sites with no mapped footprint skipped.
  Open: who owns which ground in crowded districts. No split by mine points holds up: watched mines only leaves neighbours' pits
  in (Arutmin, PTBA, HRUM 3-6x the reports); all GEM mines by distance cuts big mines short (KPC); size-weighted (current on the
  branch) misreads GEM's mine size (Tutupan loses its own pit, Borneo Indobara its main pits). Next: test Global Forest Watch
  mining concessions for real boundaries; failing that, figures beside the reports for isolated mines only, pictures for the rest.
  MOMI licence layers need a ministry token (tested Dec 2026). Method and lessons are in the satellite-mine-land-check skill.
- Ember electricity data (CC BY 4.0): national generation by fuel, to check PLN's renewable share and back the fleet charts.

## Data to deepen
- Transition and mine land readings on the 2022-2024 reports, so each stage shows a trend.
- **Hires stage without job postings** (postings dropped Dec 2026: company career pages list jobs for 5 of 20; Karirhub job pages sit
  behind Cloudflare's bot check and its search does not filter by employer; LinkedIn/JobStreet terms and paid feeds ruled out).
  Status (Dec 2026): (3) jobs implied and (5) BPS province mining jobs built in PR 'hires-evidence'; (1)+(4) reading 'hr' ready on
  climate-batch-run, waiting for the run. Ideas, preferred first: (1) headcount by business segment 2022-2025 from the reports; (3) jobs implied by each company's own
  renewables pipeline (GEM power x IRENA/ILO jobs-per-MW, modelled outside estimate); (4) contractors' commodity mix (UNTR/Pama,
  DOID/BUMA, PTRO) as where coal jobs go; (2) employees per subsidiary from annual reports; (5) BPS labour-force green occupations
  by coal province via ESCO; (6) transition leadership appointments.
- ESCO green-skill wordings into the keyword screen.
- GEM methane emitters, steel and cement trackers (lower priority). Coal terminals skipped (data from 2024).

## Infrastructure
- Workload identity federation test for the Anthropic key.
- The automated reading is tuned for coal miners' reports; utilities (PLN) and nickel companies need their own datapoints.
