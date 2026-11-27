# SANARA Intelligence: project brief

Status as of 27 November 2026. For use as project knowledge: read this before answering anything about SANARA Intelligence.

## 1. What it is

SANARA Intelligence is the data platform of SANARA Indonesia, a sustainability network of Indonesian professionals in the United States. It reads the published reports of Indonesian listed companies, records what they disclose with a link to the page, checks the figures against each other, and shows the result publicly. It is free to use.

Direction set on 18 November 2026: the platform is the **investability pipeline**. It is the screening layer in front of SANARA's business matchmaking forum (held twice so far), which is the commercial end. SANARA engages Indonesian companies directly and gives investors a risk-based, evidence-backed view of the companies it has engaged.

Working description until the framework is agreed: disclosure intelligence. Not a rating, not an assessment, not verification, not investment advice.

## 2. What is live

- Site: https://sanara-ai.vercel.app (the sanara.ai domain is not yet pointed). Code: private GitHub repository `dendriariza/sanara-ai`, branch `main`; a push deploys.
- Sections: Home, Companies, Datasets, Analysis, Sanara.AI (chat that answers only from SANARA's own data), Method, and a staff side behind sign-in.
- Datasets
  - **Workers and Green Jobs**: 50 datapoints, banks and coal companies, 2025 reports. Published as "Not reviewed".
  - **Green Project Financing**: Bank Mandiri (17 charts) and BNI (7 charts), 2020 to 2025, public under Analysis with three lenses.
  - **Climate and Emissions** (coal mining): Bukit Asam pilot, 48 datapoints, 10 charts, built but **not public**.
  - Nine further datasets exist as placeholders only.
- Reports in the repository: Mandiri (9), BNI (5), BRI (1), Bukit Asam (2), and one 2025 report each for Indo Tambangraya, Adaro Andalan, Bumi Resources and Bayan.

## 3. How the pipeline works

1. A locator picks the pages of a report worth reading.
2. Each page is read twice, once from its text and once from its image. A figure counts only where both readings agree, the figure is found on the page, and the year column checks out.
3. Where several prints of a figure exist, one primary is chosen by fixed rules; the others are listed as printed two ways or restated.
4. Arithmetic checks compare printed parts with printed totals, allowing for rounding.
5. An analysis builder turns the figures into charts. Each lens (for example investor, sustainability, disclosure quality) shows the same charts with different marks.

One pipeline serves every dataset; a dataset supplies its definitions, units, page-finding hints and checks. Runs happen on GitHub Actions through the Anthropic Batch API. Cost so far is about USD 1 to 2 per report. The budget ceiling is USD 300 to 500 a month.

## 4. Standing rules

- The platform is fully in English. Anything found only in Indonesian is translated; quotes stay as printed.
- Figures are recorded as printed, with the page. Nothing is calculated unless it is labelled as SANARA's calculation.
- Everything machine-read is shown as "Not reviewed" until a person has reviewed it.
- Marks and readings state facts, not verdicts. Anything adverse about a named company is reviewed by a person before it is published.
- A source of uncertain origin is labelled "Third-party source", not named.
- Agree the design before building. Definitions are approved before a dataset is run.
- Site copy is professional and concise. Design reference: watershed.com/platform.
- Public bios do not name anyone's employer.

## 5. Findings worth knowing

**Bank Mandiri and BNI (Green Project Financing)**
- No report names the borrowers that received green or sustainability bond proceeds; allocation is disclosed by category only.
- BNI: sustainable financing fell from 29.6% of total loans in 2021 to 22.3% in 2025, because total loans grew faster.
- BNI's 2022 green bond: two reports give the same as-of date with different allocated amounts (IDR 3,853 billion and IDR 4,363 billion).

**Bukit Asam (Climate and Emissions), 2025**
- Scope 1 and 2: 1.18 Mt CO2e, up 42% from 2022.
- Land-use change: 0.85 Mt, printed outside the Scope 1 total.
- Scope 3 as printed: 415 tCO2e, business air travel only. Emissions from burning the coal sold are printed as a dash.
- SANARA estimate of emissions from the 45.4 Mt of coal sold: about 83 Mt CO2 (IPCC 2006 default for sub-bituminous coal, 1.816 tCO2 per tonne), roughly 70 times the printed Scope 1 and 2.
- The reduction target is measured against a business-as-usual projection, not a base year.

## 6. Investability pipeline framework: draft, not yet agreed

Principle: the evidence required scales with the risk of the company. The pipeline produces evidence and a status; the investor decides.

| Stage | What happens | Output |
|---|---|---|
| 1. Universe | Every Indonesian listed company enters, by sector | Company list |
| 2. Inherent risk tier | Sector sets the tier before any company data | High / Medium / Low |
| 3. Disclosure read | The pipeline reads the datasets the tier requires | Figures, checks, gaps |
| 4. Engagement | The company confirms, corrects or explains; responses are published beside the figures | "Confirmed by company" |
| 5. Forum-ready | A due-diligence pack goes to investors at the matchmaking forum | Investor pack, annual monitoring |

Per company, an investor sees three things side by side, never combined into one score: **exposure**, **management**, **evidence quality**.

Controls: the same rules for partners and non-partners; partner status disclosed; a company can respond to a figure but cannot edit it; every figure links to its page; the machine reading is governed as a model (SR 11-7 discipline).

It builds on the earlier assessment framework v0.1 (TPRM-style tiering, SR 11-7, IOSCO 2021, OJK PSPK 1 and 2).

## 7. Open decisions

**Framework**
1. Is the risk tier set by sector only, or sector plus size?
2. Three views with no combined score: agreed?
3. Does engagement gate the forum, so a company cannot be presented to investors without responding?
4. Wording for investors: "risk-based screening" is proposed in place of "safely invest"; a securities lawyer's view is needed before the forum uses the framing.

**Platform**
5. Publish Bukit Asam's Climate and Emissions pages?
6. Links to Bukit Asam's 2023 and 2022 sustainability reports (needed for 2020 and 2021 emissions).
7. Review of the 48 Climate and Emissions definitions (workbook v0.3), then the other four coal companies.
8. Do the two third-party charts on Mandiri's lending page stay live?
9. A translation step for documents published only in Indonesian.

**Organisation**
10. SANARA has no legal entity; partner agreements and forum contracts need one.
11. Independence when a company is both a forum partner and a subject of the data.
12. A two-person review team is the limit on how much can move from "Not reviewed" to reviewed.

## 8. Reference files

- `taxonomy/green-financing/SANARA_Green_Financing_Datapoints_v0.2.xlsx`
- `taxonomy/climate-emissions/SANARA_Climate_Emissions_Datapoints_v0.3.xlsx`
- `SANARA_ESG_Assessment_Framework.docx` v0.1
- Product reference: World Benchmarking Alliance. SANARA's edge over it: page-level evidence, confirmed gaps, and Sanara.AI.
