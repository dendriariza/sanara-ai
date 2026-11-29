"""Workers and Green Jobs, version 2.1 (draft): what is added to the 50 datapoints of version 2, and why.

Version 2 was written for banks. Read against ten coal companies' 2025 reports it returns nothing on the green-jobs block:
no report labels any job as green, defines the term, or counts green workers. Version 2.1 keeps the 50 datapoints, makes
four of them sector-neutral, and adds a transition module (X01 to X12) that records what a company in a declining sector
does print about its workers: closure plans, diversification, contractor dependence, local hiring, collective agreements.

Run this file to write definitions.json here and the copy the site reads at lib/wgj/definitions.json. Edit the script, run it,
commit both. The 50 datapoints of version 2 stay in taxonomy/methodology/Datapoints_Methodology_v2.xlsx, which is the QC team's file.
"""
import json, pathlib

HERE = pathlib.Path(__file__).resolve().parent
SITE = HERE.parent.parent / "lib" / "wgj" / "definitions.json"

COMMON = ("Record the figure and its unit exactly as printed, for each year column. Company level (group) first; when the report "
          "prints the figure for one subsidiary or site only, record it and name the subsidiary or site in the boundary note. "
          "A target or plan is recorded only where the datapoint asks for one.")

def dp(id, name, definition, rule, type, unit, allowed, keywords):
    return {"id": id, "block": "X", "blockName": "Transition", "name": name, "definition": definition, "rule": rule,
            "type": type, "unit": unit, "allowed": allowed, "scope": "Coal mining", "keywords": keywords}

DATAPOINTS = [
    dp("X01", "Mine closure plan and end date",
       "A closure plan exists for the company's coal mines, and the report says when mining is planned to end or the licence expires.",
       "Y when a closure plan is stated as prepared or approved. Record the closure year, licence expiry or remaining reserve life as printed, per site when that is how it is printed. A reclamation programme alone is not a closure plan.",
       "Y/N + Text", "Y/N; year", "Y, N; year or years of reserve life",
       ["mine closure", "penutupan tambang", "pascatambang", "post-mining", "life of mine", "umur tambang", "IUPK", "PKP2B", "reserve life"]),
    dp("X02", "Employees at mines closing by 2040",
       "Employees working at coal sites whose stated end date (X01) falls in or before 2040.",
       COMMON + " Recorded only when the report prints headcount for the site and an end date for it. Nothing is estimated.",
       "Number", "Persons", "Number (0 allowed)",
       ["headcount by site", "karyawan berdasarkan lokasi", "by work location", "site employees"]),
    dp("X03", "Reskilling or redeployment for coal workers",
       "A programme that prepares the company's own coal workers for other work, inside or outside the company.",
       "Y when the report describes a programme for its own workers that it ties to the business moving away from coal. General training does not count. Record the number of participants when printed; a statement without a figure is Disclosed, qualitative.",
       "Y/N + Number", "Y/N; Persons", "Y, N; participants",
       ["reskilling", "upskilling", "redeployment", "alih profesi", "transisi", "just transition", "transition to clean energy roles", "internal mobility"]),
    dp("X04a", "Revenue from non-coal business",
       "Share of the year's revenue that does not come from coal mining, coal trading or coal services.",
       COMMON + " The company's own split is used. If only segment revenue in currency is printed, the share is calculated from the same table and marked as calculated.",
       "Number", "% of revenue", "Number",
       ["non-coal revenue", "pendapatan non-batubara", "non coal", "diversification", "segment revenue"]),
    dp("X04b", "Non-coal revenue target",
       "The share of revenue the company says will come from non-coal business, and by when.",
       "Record the share and the target year as printed. When a later report moves the year or the share, both are kept and the change is shown as a revision.",
       "Text", "% by year", "Share and year",
       ["50% non-coal", "target", "by 2025", "by 2028", "by 2030", "diversification target"]),
    dp("X05", "Employees in non-coal businesses",
       "Employees working in the company's renewable energy, minerals, electric vehicle, forestry or other non-coal businesses.",
       COMMON + " Recorded only when headcount is printed by business, subsidiary or segment. A list of subsidiaries without headcount is Not disclosed.",
       "Number", "Persons", "Number (0 allowed)",
       ["employees by business unit", "karyawan per entitas anak", "by subsidiary", "by segment", "headcount by company"]),
    dp("X06", "Renewable generating capacity",
       "Installed renewable capacity the company owns, alone or through a joint venture.",
       COMMON + " Installed capacity only. Capacity under construction or contracted, and capacity targets, go in the notes with their year.",
       "Number", "MW", "Number (0 allowed)",
       ["installed capacity", "kapasitas terpasang", "MWp", "MW", "solar PV", "PLTS", "hydro", "PLTA", "PLTM"]),
    dp("X07", "Capital spending on non-coal or low-carbon business",
       "Capital spending in the year on businesses other than coal, or that the company labels green or low-carbon.",
       COMMON + " The company's own label decides. Group capital spending without a split is Not disclosed.",
       "Number", "Currency as printed", "Number",
       ["capital expenditure", "belanja modal", "capex", "green investment", "investasi hijau", "non-coal investment"]),
    dp("X08", "Outsourced and contractor share of the workforce",
       "Workers who are not employees (J03) as a share of employees plus those workers (G10 + J03).",
       "Calculated from J03 and G10 when both are printed for the same boundary and year; marked as calculated. Not calculated when one covers the parent only and the other the group.",
       "Number", "% of all workers", "Number, calculated",
       ["outsourced", "alih daya", "contractor workers", "mitra kerja", "workers who are not employees", "GRI 2-8"]),
    dp("X09", "Local hire share",
       "Share of the workforce hired from the area around the company's operations.",
       COMMON + " 'Local' is used as the report defines it (village ring, regency or province); the definition is copied into the boundary note.",
       "Number", "% of workforce", "Number",
       ["local hire", "tenaga kerja lokal", "putra daerah", "local workforce", "local employees", "GRI 202-2"]),
    dp("X10", "Collective labour agreement coverage",
       "Share of employees covered by a collective labour agreement (PKB).",
       COMMON + " When coverage is printed for one subsidiary, record it and name the subsidiary; do not present it as the group figure.",
       "Number", "% of employees", "Number",
       ["collective bargaining", "perjanjian kerja bersama", "PKB", "serikat pekerja", "labor union", "GRI 2-30"]),
    dp("X11", "Worker consultation on closure or transition",
       "Workers or their unions are consulted on mine closure, diversification or changes to jobs that follow from them.",
       "Y when the report describes consultation with workers or unions on these subjects specifically. General grievance channels and town halls do not count.",
       "Y/N", "Y/N", "Y, N",
       ["bipartite", "LKS bipartit", "consultation with workers", "union consultation", "operational changes", "GRI 402-1"]),
    dp("X12", "Provinces where the company mines coal",
       "The provinces of the company's operating coal mines.",
       "List the provinces as printed. Offices, ports and non-coal sites are left out.",
       "Text", "Provinces", "List",
       ["Kalimantan Timur", "East Kalimantan", "Kalimantan Selatan", "South Kalimantan", "Sumatera Selatan", "South Sumatra", "Kalimantan Tengah", "wilayah operasi"]),
]

AMENDMENTS = [
    {"id": "G14a, G14b", "change": "Not applicable outside banking. They are left out of the count of applicable datapoints for other industries, so a non-bank is measured against 48."},
    {"id": "T03, T04", "change": "Widened from sustainable finance training to environmental, energy-transition or sustainable finance training for the company's own employees."},
    {"id": "R01", "change": "Now also counts mining competency certificates: operational supervisor certificates (POP, POM, POU) and occupational safety (K3) licences, alongside BNSP and SKKNI-based certificates."},
    {"id": "R02", "change": "Widened from sustainable finance certifications to environmental and energy certifications (for example environmental supervisor, wastewater operations officer, energy manager, energy auditor)."},
]

TIERS = [
    {"key": "labelled", "name": "Labelled green by the company", "rule": "Jobs or headcount the report itself calls green (G08, G09). Shown as printed."},
    {"key": "matched", "name": "Matched to the national green occupation map", "rule": "Roles or units the report names (G07, G12, X05) that match a title on the reference list of green occupations (Peta Okupasi Nasional Green Jobs, KKNI, 2022). The match is SANARA's and is marked as such; a role named only as a training topic is not a job and is flagged."},
    {"key": "exposed", "name": "Working in coal", "rule": "Headcount the report places at coal mines or in coal services (X02, and G11 where split by site). Counted only when the report prints it."},
    {"key": "unsplit", "name": "Not split by the report", "rule": "Everyone else. When a report gives no headcount by business or site, the whole workforce falls here and no tier is estimated."},
]

ANALYSES = [
    ("structure", "Who the work depends on", "Permanent, fixed-term and outsourced workers, and the outsourced share against peers.", "built"),
    ("disclosure", "What the report prints about jobs", "Datapoints disclosed of those that apply, the green-jobs block, and how the two readings agreed.", "built"),
    ("terms", "Pay, security and progression as printed", "Minimum wage, social security, turnover, review and parental leave.", "built"),
    ("inclusion", "Women in the workforce and in management", "Against peers, with the basis of each figure.", "built"),
    ("training", "Training hours", "Against peers, with the basis of each figure.", "built"),
    ("safety", "Fatalities and injury rates", "Employees and contractors separately, as printed.", "built"),
    ("transition", "How far the shift away from coal has gone", "Non-coal revenue against its target, renewable capacity, closure plans, reskilling, collective agreements, local hiring.", "pilot: one company"),
    ("checks", "Whether the workforce figures agree", "Counts against rates, sums against totals, and figures restated in a later report.", "pilot: one company"),
    ("tiers", "Green workforce by tier", "Labelled, matched, working in coal, not split.", "needs headcount by business or site"),
    ("regional", "Workers by province and regency", "Employees and contractors in each mining province.", "needs X12 and site headcount for every company"),
    ("reskilling-gap", "Coal workers against reskilling places", "Headcount working in coal against participants in transition programmes.", "needs X02 and X03"),
    ("closure-cost", "Workforce obligations at closure", "Post-employment obligations in the financial statements and statutory severance for workers at closing sites. A SANARA estimate.", "needs financial statements and X02"),
    ("adjacency", "Which coal roles map to which green occupations", "Role by role, on the national occupation map's competency levels.", "needs expert review"),
]

def main():
    out = {"version": "2.1-draft", "dataset": "workers-green-jobs", "industry": "Coal mining",
           "base": {"version": "2", "datapoints": 50, "applicableOutsideBanking": 48},
           "datapoints": DATAPOINTS, "amendments": AMENDMENTS, "tiers": TIERS,
           "analyses": [{"key": k, "name": n, "covers": c, "status": s} for k, n, c, s in ANALYSES]}
    text = json.dumps(out, indent=1, ensure_ascii=False) + "\n"
    (HERE / "definitions.json").write_text(text)
    SITE.parent.mkdir(parents=True, exist_ok=True); SITE.write_text(text)
    print(f"{len(DATAPOINTS)} transition datapoints, {len(AMENDMENTS)} amendments, {len(TIERS)} tiers, {len(ANALYSES)} analyses")

if __name__ == "__main__":
    main()
