"""English search keywords per datapoint.

The QC team's methodology lists mostly Indonesian terms, so English-edition reports (and the English half of bilingual
reports) were being routed poorly. These lists are added to the team's own keywords at load time; they never replace
them. Phrases are preferred over single words to keep the number of pages sent to the model down.
The QC team can overrule any of these by filling `keywords_en` in the taxonomy workbook: both sets are used.
"""
KEYWORDS_EN = {
    "G01": ["sustainability report"],
    "G02": ["integrated report", "integrated annual report"],
    "G03": ["GRI content index", "reporting standard", "in accordance with GRI", "with reference to GRI", "SASB"],
    "G04": ["independent assurance", "assurance statement", "limited assurance", "external assurance", "AA1000", "ISAE 3000"],
    "G05": ["green jobs", "green job", "green skills", "green talent", "green workforce"],
    "G06": ["definition of green jobs", "green jobs are", "green jobs refer", "defined as green"],
    "G07": ["sustainability officer", "ESG analyst", "environmental engineer", "energy manager", "ESG specialist", "sustainability specialist"],
    "G08": ["number of green workers", "green workforce", "green employees", "green talent"],
    "G09": ["percentage of green", "proportion of green", "share of green"],
    "G10": ["total employees", "number of employees", "total workforce", "employee demographics", "headcount", "employee composition"],
    "G11": ["by business unit", "by region", "by function", "by location", "by department", "by work unit", "by organizational level", "by position level"],
    "G12": ["sustainable finance unit", "ESG division", "ESG group", "ESG unit", "sustainability unit", "sustainability team", "ESG desk"],
    "G14a": ["sustainable business activities", "sustainable financing", "sustainable portfolio", "sustainable finance portfolio", "green financing", "green loan portfolio"],
    "G14b": ["share of sustainable financing", "percentage of sustainable financing", "of total loans", "of total loan portfolio", "of total financing"],
    "G15": ["just transition", "reskilling", "upskilling", "workforce transition"],
    "G16": ["Bappenas", "green jobs roadmap", "national roadmap", "Ministry of Manpower", "national development planning"],
    "C01": ["minimum wage", "regional minimum wage", "provincial minimum wage"],
    "C02": ["entry level wage", "entry-level wage", "lowest wage", "standard entry level", "ratio of entry level", "minimum wage ratio"],
    "C03": ["gender pay", "ratio of basic salary", "remuneration of women to men", "equal pay", "pay gap", "salary ratio"],
    "J01": ["permanent employees", "permanent employee", "permanent staff"],
    "J02": ["contract employees", "non-permanent", "fixed-term", "temporary employees"],
    # reports also write "Non-Employees Workers", "Subkontraktor / Subcontractor" or only the GRI 2-8 code beside the table
    "J03": ["outsourced", "outsourcing", "third-party workers", "workers who are not employees", "non-employee workers", "non-employees workers",
            "subcontractor workers", "subcontractor", "GRI 2-8", "tenaga kerja bukan karyawan", "pekerja yang bukan karyawan", "subkontraktor", "alih daya"],
    "J04a": ["fatalities", "fatality", "fatal accident", "zero fatality", "zero accident", "work-related death"],
    "J04b": ["contractor fatalities", "contractor fatality", "fatalities among contractors"],
    "J05": ["LTIFR", "lost time injury", "frequency rate", "safe man hours", "injury rate"],
    "J06": ["ISO 45001", "SMK3", "OHS management system", "occupational health and safety management system", "OHSAS"],
    "J07": ["BPJS", "social security", "employment social security", "health insurance programme", "health insurance program"],
    "P01": ["turnover rate", "employee turnover", "attrition", "employees leaving", "turnover"],
    "P02": ["performance appraisal", "performance review", "performance evaluation", "performance assessment"],
    "P03": ["number of promotions", "promoted", "promotions", "promotion"],
    "P04": ["career path", "career development", "talent pool", "succession", "talent management"],
    "T01": ["training hours", "average training hours", "average hours of training", "hours of training per employee"],
    "T02": ["training cost", "training expenses", "training budget", "training investment", "training and development costs", "education and training costs"],
    "T03": ["environmental training", "sustainable finance training", "ESG training", "energy efficiency training", "climate risk training", "sustainability training"],
    "T04": ["training participants", "number of participants", "participants"],
    "R01": ["competency certification", "certified employees", "BNSP", "professional certification", "risk management certification"],
    "R02": ["energy manager", "energy auditor", "environmental certification", "sustainable finance certification", "ESG certification"],
    "M01": ["employee volunteering", "employee volunteers", "volunteer", "tree planting", "employee environmental program"],
    "M02": ["employee engagement survey", "engagement score", "engagement index", "employee satisfaction", "employee engagement"],
    "F01": ["flexible working", "flexible work", "work from home", "WFH", "hybrid working", "work from anywhere", "remote work"],
    "F02a": ["maternity leave", "parental leave", "entitled to parental leave"],
    "F02b": ["paternity leave", "parental leave", "leave for male employees"],
    "F03": ["return to work", "return-to-work rate", "returned to work after", "retention rate"],
    "I01": ["female employees", "women employees", "gender composition", "employees by gender", "gender diversity"],
    "I02": ["women in management", "female managers", "women in leadership", "female leaders", "managerial positions", "women in senior management"],
    "I03": ["employees with disabilities", "persons with disabilities", "disabled employees", "disability"],
    "I04": ["equal opportunity", "equal opportunities", "anti-discrimination", "non-discrimination", "diversity and inclusion"],
    "E03": ["ESG rating", "ESG risk rating", "ESG score", "Sustainalytics", "MSCI"],
    "E04": ["ESG Leaders", "SRI-KEHATI", "ESG Quality 45", "ESG index", "IDX ESG"],
    "E05": ["sanctions", "sanction", "industrial relations dispute", "violation", "pollution", "fines", "non-compliance"],
}

# Green-jobs terms from the SANARA Green Vocabulary Library (built by vocab_to_keywords.py), added after the lists above.
import json as _json, pathlib as _pathlib
_g = _pathlib.Path(__file__).with_name("keywords_green.json")
if _g.exists():
    for _k, _v in _json.load(open(_g)).items():
        _have = {x.lower() for x in KEYWORDS_EN.get(_k, [])}
        KEYWORDS_EN[_k] = KEYWORDS_EN.get(_k, []) + [x for x in _v if x.lower() not in _have]
