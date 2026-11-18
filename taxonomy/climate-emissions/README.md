# Climate and Emissions: definitions and pilot

Second dataset on the pilot pipeline. Coal mining first; the pilot company is Bukit Asam (PTBA).

- `build_definitions.py` writes `definitions.json` (v0.3: 48 datapoints in five groups). Edit the script, run it, commit both.
- `companies.json`: one entry per company with its report links, notes and chart caveats.
- `runs/`: the stored readings of each report (`ce_<time>_<id>.json`). The latest run of each report is combined into `lib/ce/run.json`
  and `lib/ce/analysis.json` by `python3 -I pipeline/gpf_run.py --dataset ce --combine-only`.

To read a report: run the `gpf-run` workflow with `dataset = ce` and the PDF under `reports/`.

What is shared with Green Project Financing (`pipeline/gpf_run.py`): the page reader, the two readings and their comparison, the on-page
gates, the choice of a primary figure, and the printed-two-ways and restated checks. What differs is in `pipeline/ce_profile.py`
(page instructions, units, page finding, arithmetic checks) and `pipeline/ce_analysis.py` (charts and lenses).

Rules specific to this dataset
- Company-level figures only. A table for one mine, port or subsidiary is not a datapoint.
- Scope 3 printed in nested tables (directors only, then all employees): the widest table is the Scope 3 total. Applied in code as
  well as stated in the definition, because the stored runs up to 18 November 2026 were read before the sentence was added.
- Intensity per tonne and per revenue are separate datapoints; the printed unit decides which one a figure is.
- The estimate of emissions from burning the coal sold is SANARA's calculation (coal sold x IPCC 2006 default for sub-bituminous
  coal: 18.9 TJ per thousand tonnes x 96.1 tCO2 per TJ = 1.816 tCO2 per tonne). It is labelled as an estimate wherever it appears.

The analyses are not public: `lib/analysisData.ts` has `live: false` for this dataset until a person has looked at them.
