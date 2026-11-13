# Green Project Financing: definitions and pilot

`SANARA_Green_Financing_Datapoints_v0.2.xlsx` is the working file for the dataset while it is piloted on Bank Mandiri.
It holds the datapoint definitions, the instrument record, the figures read so far, the checks on them, the findings and the sources.

The site reads two files made from it:

- `lib/gpf/public.json`: stages, definitions and documents, shown on `/datasets/green-project-financing/`
- `lib/gpf/staff.json`: pilot figures, checks, allocation history and findings, shown only on `/admin/datasets/green-project-financing/` (analyst or admin sign-in)

To update the site after the workbook changes:

1. Rebuild or edit the workbook (`build_workbook.py` writes it; open and save it in Excel or recalculate with LibreOffice so formula results are stored).
2. Edit the stage notes at the top of `pipeline/gpf_export.py` if the work has moved on.
3. Run `python3 -I pipeline/gpf_export.py` and commit the two JSON files.

Public definitions are made company-neutral by the export: examples taken from the pilot company's reports are removed.
Nothing in this folder is in the database. Figures are extracted only after the definitions and documents are settled.
