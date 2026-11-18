"""Climate and Emissions (coal mining): datapoint definitions, v0.1. Writes definitions.json beside this file.

Scoped on PT Bukit Asam's Sustainability Report 2025 before any extraction. The rules below follow how coal miners print these
figures: several 'totals' for emissions on neighbouring pages, tables for a single mine or port beside company tables, years
printed down the rows, and Indonesian number separators.

  python3 -I taxonomy/climate-emissions/build_definitions.py
"""
import json, pathlib

COMPANY = ("Company level only. A row for one mine, port, unit or subsidiary is not this datapoint, even when its label is the same; "
           "leave it unmapped. If the report prints only site figures and no company figure, record nothing.")
PRINTED = "Record the figure and its unit exactly as printed, for each year column."

B = {"A": "Operating base", "B": "Greenhouse gas emissions", "C": "Energy", "D": "Targets and transition", "E": "Climate risk and governance"}
D = []


def num(i, name, unit, definition, rule, kw, allowed="Number (0 allowed)", scope="Company"):
    D.append({"id": i, "block": {"OP": "A", "EM": "B", "EN": "C", "TR": "D", "CR": "E"}[i[:2]], "name": name, "definition": definition,
              "rule": rule, "type": "Number", "unit": unit, "allowed": allowed, "scope": scope, "keywords": kw})


def stmt(i, name, typ, allowed, definition, rule, kw):
    D.append({"id": i, "block": {"OP": "A", "EM": "B", "EN": "C", "TR": "D", "CR": "E"}[i[:2]], "name": name, "definition": definition,
              "rule": rule, "type": typ, "unit": "—", "allowed": allowed, "scope": "Company", "keywords": kw})


# ---------------------------------------------------------------- A operating base
num("OP01", "Coal production", "Million tonnes", "Coal mined by the company and its consolidated mines in the year.",
    f"{PRINTED} {COMPANY} Production, not sales or shipments. A production target or plan is not recorded.",
    ["coal production", "produksi batu bara", "produksi batubara", "total produksi", "production volume", "volume produksi", "realisasi produksi", "juta ton", "million tons"])
num("OP02", "Coal sales volume", "Million tonnes", "Coal sold in the year, domestic and export together.",
    f"{PRINTED} {COMPANY} The total only; domestic and export rows are left unmapped.",
    ["coal sales", "penjualan batu bara", "penjualan batubara", "sales volume", "volume penjualan", "juta ton", "million tons"])
num("OP03", "Overburden removed", "Million bcm", "Waste rock and soil removed to reach the coal, in the year.",
    f"{PRINTED} {COMPANY}", ["overburden", "tanah penutup", "pengupasan", "lapisan penutup", "bcm"])
num("OP04", "Stripping ratio", "bcm per tonne", "Overburden removed per tonne of coal mined, as the company prints it.",
    f"{PRINTED} {COMPANY} Do not calculate it from OP03 and OP01.", ["stripping ratio", "nisbah kupas", "rasio pengupasan", "strip ratio"])
num("OP05", "Coal reserves", "Million tonnes", "Mineable coal reserves at year end (proved and probable together), as stated by the company.",
    f"{PRINTED} {COMPANY} Reserves, not resources. If only resources are printed, record nothing.",
    ["coal reserves", "cadangan batu bara", "cadangan batubara", "cadangan tertambang", "mineable reserves", "proved and probable"])
num("OP06", "Revenue", "IDR billion", "Consolidated revenue for the year, as printed in the sustainability report.",
    f"{PRINTED} Used only as the denominator of the company's own emission and energy intensity per revenue.",
    ["pendapatan usaha", "total revenue", "pendapatan (juta", "revenue in", "revenue (million"])

# ---------------------------------------------------------------- B emissions
num("EM01", "Scope 1 emissions", "tCO2e", "Direct greenhouse gas emissions from sources the company owns or controls, as the company totals them.",
    f"{PRINTED} {COMPANY} Take the row the company labels as its Scope 1 total (in ISO 14064 reports: Category 1, direct emissions). "
    "Where a table prints one total without land-use change and a second total with it, this is the total WITHOUT land-use change; "
    "the land-use line goes to EM08 and the second total to EM09. Sub-rows by fuel or facility are left unmapped.",
    ["scope 1", "cakupan 1", "emisi langsung", "direct emissions", "direct ghg", "emisi grk langsung", "kategori 1", "category 1"])
num("EM02", "Scope 2 emissions", "tCO2e", "Indirect emissions from purchased electricity, heat or steam. Location-based, or the only Scope 2 figure when the method is not stated.",
    f"{PRINTED} {COMPANY} The total only; rows by site or grid are left unmapped.",
    ["scope 2", "cakupan 2", "emisi tidak langsung", "purchased electricity", "listrik yang dibeli", "energy indirect", "kategori 2", "category 2"])
num("EM03", "Scope 2 emissions, market-based", "tCO2e", "Scope 2 calculated with supplier-specific or contractual emission factors, where the company prints it beside a location-based figure.",
    f"{PRINTED} {COMPANY} Only when the page says 'market-based'.", ["market-based", "market based", "berbasis pasar"])
num("EM04", "Scope 1 and 2 emissions, printed total", "tCO2e", "The company's own total of Scope 1 and Scope 2.",
    f"{PRINTED} {COMPANY} Only a total the page labels as Scope 1 and 2 (or total operational emissions). Never add EM01 and EM02 yourself.",
    ["scope 1 and 2", "scope 1 dan 2", "cakupan 1 dan 2", "total ghg emissions", "total emisi grk", "total emisi", "total emissions"])
num("EM05", "Scope 3 emissions, printed total", "tCO2e", "Other indirect emissions in the value chain, as the company totals them.",
    f"{PRINTED} {COMPANY} The printed Scope 3 total, whatever categories it covers; the categories covered are recorded in EM07. Where Scope 3 is printed in "
    "separate tables for a narrower and a wider group (directors only, then all employees), only the widest is this datapoint.",
    ["scope 3", "cakupan 3", "other indirect", "tidak langsung lainnya", "value chain", "rantai nilai"])
num("EM06", "Scope 3: use of sold products", "tCO2e", "Emissions from customers burning the coal the company sold (GHG Protocol category 11; in ISO 14064 reports, emissions from the use of the company's products).",
    f"{PRINTED} {COMPANY} A dash or 'not calculated' is recorded as printed and does not mean zero.",
    ["use of sold products", "penggunaan produk", "category 11", "kategori 11", "use of company products", "pembakaran batu bara oleh", "downstream"])
stmt("EM07", "Scope 3 categories reported", "Text", "List",
     "Which Scope 3 categories the printed Scope 3 total covers.",
     "List the categories the page says are included, in the report's own words (for example 'business air travel'). Copy the sentence or table heading that says so.",
     ["scope 3", "cakupan 3", "perjalanan dinas", "business travel", "air travel", "kategori 3", "category 3"])
num("EM08", "Land-use change emissions", "tCO2e", "Emissions from land clearing, deforestation or land conversion (LULUCF), where the company prints them as a line of their own.",
    f"{PRINTED} {COMPANY} Emissions, not removals; sequestration or reforestation absorption is left unmapped.",
    ["lulucf", "land use change", "perubahan penggunaan lahan", "deforestasi", "deforestation", "konversi lahan", "land conversion", "land use, land use"])
num("EM09", "Direct emissions including land-use change, printed total", "tCO2e", "A second direct-emissions total that adds land-use change to Scope 1, where the company prints one.",
    f"{PRINTED} {COMPANY} Only when the table prints this larger total beside the Scope 1 total.",
    ["jumlah (2)", "total (2)", "langsung dan pembuangan", "direct greenhouse gas (scope 1) and discharge"])
num("EM10", "Fugitive methane from mining", "tCO2e", "Methane released from coal seams during mining (coal mine methane), in CO2-equivalent.",
    f"{PRINTED} {COMPANY} If printed in tonnes of CH4, record it with that unit as printed. Methane from waste water or landfill is not this datapoint.",
    ["fugitive", "fugitif", "methane", "metana", "coal mine methane", "ch4", "emisi fugitive"])
num("EM11", "Emission intensity per tonne of coal", "tCO2e per tonne", "Emissions per tonne of coal produced, as the company prints it.",
    f"{PRINTED} {COMPANY} Do not calculate it. If the page prints intensity only for single sites, record nothing here.",
    ["emission intensity", "intensitas emisi", "tco2e/ton", "per ton", "ghg intensity", "intensitas grk"], allowed="Decimal")
num("EM12", "Emission intensity per revenue", "tCO2e per IDR million", "Emissions per unit of revenue, as the company prints it.",
    f"{PRINTED} Record the unit exactly as printed (for example 'tCO2e/Million Rp').",
    ["emission intensity", "intensitas emisi", "per pendapatan", "per revenue", "tco2e/juta", "tco2e/million"], allowed="Decimal")
stmt("EM13", "Emissions boundary", "Text", "Text",
     "Which entities and sites the emissions figures cover.",
     "Copy the sentence that states the boundary of the emissions data (parent only, named subsidiaries, operational control, equity share). If subsidiaries or power plants are stated as excluded, copy that sentence.",
     ["boundary", "batasan", "ruang lingkup", "operational control", "kendali operasional", "entitas anak", "subsidiaries", "parent entity", "scope of the report"])
stmt("EM14", "Calculation standard", "Text", "List",
     "The standard or guideline the company says it used to calculate emissions.",
     "List the standards named for the emissions calculation (for example GHG Protocol, ISO 14064-1, IPCC 2006). Copy the sentence.",
     ["ghg protocol", "iso 14064", "ipcc", "emission factor", "faktor emisi", "metodologi", "methodology", "global warming potential", "gwp"])
stmt("EM15", "Emissions data independently assured", "Y/N", "Y; N",
     "Whether an independent party gave assurance or verification over the emissions figures.",
     "Y only if the report says an independent assurer or verifier covered greenhouse gas or environmental data. N only if the report says the data was not assured.",
     ["assurance", "asurans", "verifikasi", "verification", "verified", "penjaminan", "independent", "limited assurance", "pihak independen"])
stmt("EM16", "Assurance provider", "Text", "Name or N",
     "The firm that gave assurance or verification over the report or its emissions data.",
     "The firm's name as printed, and the level of assurance if stated (limited, reasonable). Copy the sentence.",
     ["assurance", "asurans", "limited assurance", "reasonable assurance", "aa1000", "isae 3000", "pernyataan penjaminan", "assurance statement"])

# ---------------------------------------------------------------- C energy
num("EN01", "Total energy consumption", "GJ", "Energy used inside the organisation in the year, all fuels and electricity together.",
    f"{PRINTED} {COMPANY} The printed total only; rows by fuel are left unmapped. If the page prints both GJ and TJ columns, take the GJ column.",
    ["energy consumption", "konsumsi energi", "penggunaan energi", "total energy", "gigajoule", "jumlah penggunaan energi", "energy usage"])
num("EN02", "Diesel and biodiesel consumption", "Kilolitres", "Diesel fuel (including biodiesel blends such as B35 or B40) used in the year.",
    f"{PRINTED} {COMPANY} Where the fossil and the biodiesel portions of one blend are printed as two rows, leave both unmapped unless a total for the blend is printed.",
    ["solar", "diesel", "biodiesel", "b35", "b40", "bbm", "fuel consumption", "penggunaan bbm", "kiloliter", "kilolitre"])
num("EN03", "Electricity consumption", "MWh", "Electricity used in the year, purchased and self-generated together where a total is printed.",
    f"{PRINTED} {COMPANY} The unit as printed (kWh, MWh or GJ); do not convert between energy units.",
    ["electricity consumption", "penggunaan listrik", "konsumsi listrik", "kwh", "mwh", "listrik pln", "purchased electricity"])
num("EN04", "Energy intensity per tonne of coal", "GJ per tonne", "Energy used per tonne of coal produced, as the company prints it.",
    f"{PRINTED} {COMPANY} Do not calculate it.", ["energy intensity", "intensitas energi", "gj/ton"], allowed="Decimal")
num("EN05", "Renewable power capacity installed", "MWp", "Solar and other renewable generating capacity the company has installed and operating at year end.",
    f"{PRINTED} Operating capacity only. Capacity that is planned, under study or under construction is not recorded here.",
    ["plts", "solar pv", "mwp", "kwp", "tenaga surya", "renewable capacity", "kapasitas terpasang", "installed capacity", "energi baru terbarukan"])
num("EN06", "Renewable energy consumed", "GJ", "Energy from renewable sources used inside the organisation in the year, as a printed line.",
    f"{PRINTED} {COMPANY} The biodiesel portion of a blend counts only where the company itself totals it as renewable.",
    ["renewable energy", "energi terbarukan", "sumber energi terbarukan", "renewable source", "energi baru terbarukan"])

num("EN07", "Energy intensity per revenue", "GJ per IDR million", "Energy used per unit of revenue, as the company prints it.",
    f"{PRINTED} Record the unit exactly as printed (for example 'GJ/Million Rp').", ["energy intensity", "intensitas energi", "gj/juta", "gj/million", "per pendapatan", "per revenue"], allowed="Decimal")

# ---------------------------------------------------------------- D targets and transition
num("TR01", "Net-zero target year", "Year", "The year by which the company says it will reach net-zero emissions.",
    "The year as printed, with the sentence. A statement that the company 'supports' a national target without adopting a year of its own is recorded with that sentence, and the answer is the national year followed by '(national target)'.",
    ["net zero", "nze", "net-zero", "nol bersih", "carbon neutral", "netral karbon", "2060", "2050"], allowed="Year")
stmt("TR02", "Net-zero target coverage", "Category", "Scope 1 and 2; Scope 1, 2 and 3; Not stated",
     "Which emission scopes the net-zero target covers.",
     "Answer from the sentence that states the target. If the sentence does not name scopes, answer 'Not stated'.",
     ["net zero", "nze", "net-zero", "scope 1 dan 2", "scope 1 and 2", "scope 3", "cakupan"])
stmt("TR03", "Interim emission reduction target", "Text", "Text",
     "A dated emission reduction target short of net zero.",
     "Copy the target as printed: the reduction, what it is measured against, and the year. Record the latest target the report states for the reporting year or later.",
     ["target", "menargetkan", "penurunan emisi", "emission reduction", "reduction target", "2030", "roadmap dekarbonisasi", "decarbonization roadmap"])
stmt("TR04", "What the reduction target is measured against", "Category", "Base year; Business as usual; Intensity; Not stated",
     "Whether the reduction target is set against a fixed base year, a business-as-usual projection, or an intensity measure.",
     "Answer from the sentence that states the target. 'Business as usual' when the reduction is against a projected or BAU emissions level.",
     ["business as usual", "bau", "base year", "tahun dasar", "baseline", "intensitas", "intensity target"])
num("TR05", "Emission reduction claimed", "tCO2e", "Emissions the company says its reduction programmes avoided or reduced in the year.",
    f"{PRINTED} The company-wide total of the year's reduction programmes. Rows for single initiatives are left unmapped. Where Scope 1 and Scope 2 programme totals are printed separately and no combined total is printed, record nothing.",
    ["penurunan emisi", "emission reduction", "pengurangan emisi", "dekarbonisasi", "decarbonization", "absolute emission reduction", "hasil absolut"])
num("TR06", "Business-as-usual emissions", "tCO2e", "The projected emissions level the company measures its reductions against.",
    f"{PRINTED} Only a figure the page calls business as usual (BAU).", ["business as usual", "bau", "emisi bau"])
num("TR07", "Coal-fired power capacity owned", "MW", "Generating capacity of coal-fired power plants the company or its subsidiaries own, operating at year end.",
    f"{PRINTED} Operating plants only; record the total if printed. Plants under construction or planned are not recorded here.",
    ["pltu", "coal-fired", "steam power plant", "mulut tambang", "mine-mouth", "kapasitas pembangkit", "power plant capacity"])
num("TR08", "Revenue from outside coal", "% of revenue", "Share of revenue that does not come from selling coal.",
    f"{PRINTED} Only a share the report prints. Do not calculate it from segment figures.",
    ["non-coal", "non batu bara", "non-batubara", "diversifikasi", "diversification", "kontribusi pendapatan", "revenue contribution", "segmen"], allowed="0–100")
stmt("TR09", "Offsets or sequestration counted toward the target", "Y/N", "Y; N",
     "Whether the company counts carbon credits, offsets or sequestration toward its emission targets.",
     "Y only if the report says credits, offsets or sequestration are counted toward a target or the net-zero pathway; copy the sentence. Selling credits is not using them.",
     ["offset", "carbon credit", "kredit karbon", "spe-grk", "sequestration", "penyerapan karbon", "carbon trading", "perdagangan karbon", "reforestation"])
num("TR10", "Low-carbon capital expenditure", "IDR billion", "Money spent in the year on renewable energy, decarbonisation or other low-carbon projects, where the company prints a figure.",
    f"{PRINTED} Spending in the year, not a multi-year plan or a project's total value.",
    ["capex", "belanja modal", "capital expenditure", "investasi hijau", "green investment", "biaya lingkungan", "low-carbon investment"])

# ---------------------------------------------------------------- E climate risk and governance
stmt("CR01", "Board-level oversight of climate", "Y/N", "Y; N",
     "Whether the board of directors or commissioners, or a named board committee, is stated as responsible for climate-related risks and opportunities.",
     "Y only if the report names the body and says it oversees climate matters; copy the sentence.",
     ["oversight", "pengawasan", "dewan komisaris", "direksi", "committee", "komite", "climate-related", "terkait iklim", "ifrs s2", "tcfd", "governance", "risk monitoring committee", "komite pemantau risiko"])
stmt("CR02", "Climate scenario analysis performed", "Y/N", "Y; N",
     "Whether the company says it has tested its business against climate scenarios.",
     "Y only if the report says a scenario analysis was carried out; copy the sentence. A plan to do one is N.",
     ["scenario analysis", "analisis skenario", "skenario iklim", "climate scenario", "resilience", "ketahanan iklim"])
stmt("CR03", "Scenarios named", "Text", "List",
     "The climate scenarios the analysis used.",
     "List the scenarios as named (for example IEA NZE, RCP 8.5, SSP2-4.5, NGFS). Copy the sentence.",
     ["rcp", "ssp", "iea", "ngfs", "net zero emissions by 2050", "1.5", "2°c", "skenario"])
stmt("CR04", "Physical climate risks identified", "Y/N", "Y; N",
     "Whether the report identifies physical climate risks to its operations (flood, extreme rainfall, drought, heat).",
     "Y only if specific physical risks to the company's own operations are named; copy the sentence.",
     ["physical risk", "risiko fisik", "banjir", "flood", "curah hujan", "rainfall", "extreme weather", "cuaca ekstrem", "drought", "kekeringan"])
stmt("CR05", "Internal carbon price used", "Y/N", "Y; N",
     "Whether the company applies an internal carbon price in planning or investment decisions.",
     "Y only if the report says the company itself applies a carbon price internally; copy the sentence. Describing carbon tax or carbon trading as a risk is N.",
     ["internal carbon price", "harga karbon internal", "carbon pricing", "harga karbon", "nilai ekonomi karbon", "shadow price"])
stmt("CR06", "Carbon price applied", "Text", "Text",
     "The internal carbon price, as printed.",
     "The price and its unit as printed (for example 'USD 5 per tCO2e'), with the sentence.",
     ["internal carbon price", "harga karbon", "per tco2e", "usd/tco2e", "rp/tco2e"])
stmt("CR07", "Climate reporting frameworks claimed", "Text", "List",
     "The climate disclosure frameworks the report says it follows.",
     "List those the report says it applies or refers to for climate disclosure (TCFD, IFRS S2, CDP, PSPK 2). Copy the sentence.",
     ["tcfd", "ifrs s2", "cdp", "pspk", "issb", "task force on climate"])
stmt("CR08", "Covered by Indonesia's emission cap for power plants", "Y/N", "Y; N",
     "Whether the company says any of its power plants fall under the national emission cap and trading scheme for coal-fired power (PTBAE-PU).",
     "Y only if the report says a plant of the company or its subsidiaries is covered or has received an emission cap; copy the sentence.",
     ["ptbae", "batas atas emisi", "emission cap", "cap and trade", "perdagangan karbon", "carbon trading", "bursa karbon", "idxcarbon"])
stmt("CR09", "Financial effect of climate risk quantified", "Y/N", "Y; N",
     "Whether the report puts a monetary figure on any climate-related risk or opportunity.",
     "Y only if a currency amount is printed for a climate risk or opportunity; copy the sentence with the amount.",
     ["financial impact", "dampak keuangan", "dampak finansial", "financial effect", "potential financial", "anticipated financial"])

for d in D: d["blockName"] = B[d["block"]]
ids = [d["id"] for d in D]
assert len(ids) == len(set(ids))
out = {"version": "0.3", "dataset": "climate-emissions", "industry": "Coal mining", "datapoints": D, "answerKey": [], "allocationKey": []}
(pathlib.Path(__file__).parent / "definitions.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
print(len(D), "datapoints;", {b: sum(d["block"] == b for d in D) for b in B})
