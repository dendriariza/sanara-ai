# Homework

Work agreed but parked. Nothing here is deleted: every dataset and chart gathered so far is kept, and these items are where it
gets used later. Newest decisions first within each section.

## Decided against
- Lens questions and lens chart paths: superseded by the seven-stage ladder; each lens's reading stays under its charts. A reader
  filter ("show charts for: workforce / investor") is the fallback if a guided route is needed later.

## Companies to add
- **Full sample: every listed bank and coal company** (decided Dec 2026). First pin both lists name by name from the exchange's
  sector classification, with what the repo holds and the latest year held. Rough counts: banks 47-48 listed, 8 with reports in
  reports/ (10 read once with BBCA and BRIS), so about 38-40 to fetch; coal 30-37 depending on whether contractors, traders and
  shippers count, 19 in the analysis plus one unused TOBA report. Mid-sized coal names first: BSSR, ABMM, TOBA, MCOL, DEWA.
  Bank reports missing 2025: BBTN, BDMN, BJTM, MEGA, NISP. Reports from company sites only (exchange site is behind a bot check).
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
- **Satellite land check (PR #13).** Closed out Dec 2026: pictures and yearly figures for 22 sites of ITMG, GEMS, BUMI, PTBA,
  AADI, HRUM, BYAN; each site labelled isolated or crowded; tree cover loss (Hansen) for isolated sites. No company comparison:
  it switches on when isolated sites carry 90% of a company's GEM output (best: BYAN 81%, ITMG 79%). What would unlock it:
  licence boundaries (MOMI needs a ministry token; Global Forest Watch concessions untested).
- Ember electricity data (CC BY 4.0): national generation by fuel, to check PLN's renewable share and back the fleet charts.

## Outside checks, next
- **PROPER ratings** (official, 2024-2025): Decree 1581/2026 and amendment 2026/2026, linked from proper.kemenlh.go.id
  (announcement 402) through ppkl.link and Google Drive; needs the PDFs downloaded in a browser, then parsing and matching to
  company sites. Candidate lists for 2025-2026 (SK 51, SK 52/2026) are direct PDFs on the same site.
- **SBTi** target status: public files.sciencebasedtargets.org/production/files/companies-excel.xlsx; terms allow citing with
  credit and link, not republishing the file. Likely shows no commitments for our coal companies.
- **Licence decision for non-commercial data**: UNEP Eye on Methane (CC BY-NC-SA 4.0), Net Zero Tracker (CC BY-NC 4.0),
  Carbon Mapper (non-commercial research). Usable only if SANARA counts as non-commercial.
- **HEESI 2025** plant-level captive power data from the energy ministry, once the file is found.

## Data to deepen
- Transition and mine land readings on the 2022-2024 reports, so each stage shows a trend.
- **Hires stage without job postings** (postings dropped Dec 2026: company career pages list jobs for 5 of 20; Karirhub job pages sit
  behind Cloudflare's bot check and its search does not filter by employer; LinkedIn/JobStreet terms and paid feeds ruled out).
  Status (Dec 2026): (3) jobs implied and (5) BPS province mining jobs merged (PR 'hires-evidence'); (1)+(4) read and merged
  (PR #18 'hires-readings'). ESCO is now in the green vocabulary library (PR #19), so (5) can use it. Ideas, preferred first: (1) headcount by business segment 2022-2025 from the reports; (3) jobs implied by each company's own
  renewables pipeline (GEM power x IRENA/ILO jobs-per-MW, modelled outside estimate); (4) contractors' commodity mix (UNTR/Pama,
  DOID/BUMA, PTRO) as where coal jobs go; (2) employees per subsidiary from annual reports; (5) BPS labour-force green occupations
  by coal province via ESCO; (6) transition leadership appointments.
- **Green jobs: banks.** Free screen on 23 bank reports gave 40 role phrases, mostly the POJK 51/2017 sustainable-finance officer
  and ESG units; the vocabulary library has almost no bank terms. Waiting on the user's review of "Bank green jobs screen - for
  review.xlsx" (hits, and the 22 Tier B finance titles from the methodology workbook). Then: add approved terms, re-run the screen,
  agree a bank section for the topic page (sustainable-finance post by year; layer bars with bank groups; unit headcount from a
  paid reading of the latest reports, about $1-2), then build.
- **Green jobs: follow-ups from the Dec 2026 paid reading** (latest report of all 19 coal companies, $1.32, not yet QC-reviewed).
  PTRO: the free screen counts "teknisi alat berat (upskilling)" as a transition role, the model found no programme; the topic page
  still shows PTRO as one of two companies with a transition role. Switch the live screen to the library terms; show the World
  Bank tier and the OJK-required group on company pages. G12 (unit headcount) found nothing for coal.
- GEM methane emitters, steel and cement trackers (lower priority). Coal terminals skipped (data from 2024).

## Infrastructure
- Workload identity federation test for the Anthropic key.
- The automated reading is tuned for coal miners' reports; utilities (PLN) and nickel companies need their own datapoints.
