# Workers and Green Jobs: version 2.1 (draft) and the coal analysis

Version 2 of the 50 datapoints was written for banks. Read against ten coal companies' 2025 reports, the green-jobs block came
back empty: no report labels a job as green, defines the term or counts green workers. Version 2.1 keeps the 50 and adds what a
company in a declining sector does print about its workers.

- `build_definitions.py` writes `definitions.json` and the site's copy, `lib/wgj/definitions.json`: the transition module
  (X01 to X12, thirteen datapoints), four amendments that make existing datapoints sector-neutral, the tiers used to classify
  green jobs, and the list of analyses with what each still needs. Edit the script, run it, commit both.
- `companies.json`: the coal companies in the analysis, their report links, the basis notes shown beside peer figures, and the
  company held out (Bumi Resources: the 2025 reading took the parent's tables, not the mining subsidiaries').
- `readings/<TICKER>.json`: a longer reading of one company's reports over several years, with page references: multi-year
  series, the transition module, revisions between reports, figures printed two ways, and any of the 50 datapoints the first
  reading missed (`added`). One so far: Indika Energy, 2023 to 2025.
- `python3 -I pipeline/wgj_analysis.py` reads every `qc_exports/QC_<TICKER>_run_*.xlsx`, keeps the latest run's rows for each
  company and reporting year, combines them with the readings, and writes `lib/wgj/analysis.json`, which the Analysis pages read.
  The latest year is each company's main view; with two or more years a company also gets time series (contract mix,
  outsourced share, women, training, turnover, fatalities, disclosure count) and a check of yearly totals and large moves.
  Peer charts compare the coal mining companies on 2025. Mining contractors (United Tractors, BUMA) get their own pages
  and series but are not in the peer charts.

Rules specific to this analysis
- A job is green only when the report says so. Roles matched to the national green occupation list are SANARA's match and are
  labelled as such; a role named only as a training topic is not a job.
- Nothing is estimated. Where a report prints no headcount by business or site, no tier is filled.
- Shares worked out from two printed figures are marked calculated. They are not worked out when the two figures have different
  boundaries (parent against group).
- Injury rates, wage ratios and turnover are shown company by company, not ranked, until each is on one basis.
- A datapoint the first reading did not find is not a confirmed gap. Where a longer reading found it, it is added and counted
  as added.

Open
- Every figure is unreviewed. Indika Energy's longer reading was done from the reports' text in one sitting.
- The transition module has not been run through the extraction pipeline; `pipeline/ce_profile.py` is the model for doing so.
- Public links for the 2022 to 2024 reports of Bukit Asam, Bayan Resources and Adaro Andalan were not recorded when they were
  fetched; those years are cited without a link until they are added to `companies.json`.
- Nothing is filled in between years, and no series is adjusted when a report changes its basis; large moves are listed instead.
