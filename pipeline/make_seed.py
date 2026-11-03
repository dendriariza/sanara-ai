"""Generates /data/seed/*.json for demo mode.

Reference data (issuers, indicator taxonomy, methodology versions) is real.
Observations in the seed are ILLUSTRATIVE (is_sample=true) and exist only so the
UI can be reviewed before the extraction pipeline output is loaded. The UI
labels them SAMPLE; production RLS hides them entirely.

Run:  python3 -I pipeline/make_seed.py
"""
import json, os, uuid, hashlib
from datetime import date

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "seed")
os.makedirs(OUT, exist_ok=True)

PIPELINE_TICKERS = ["ADRO", "ANTM", "ASII", "BBCA", "BMRI", "ICBP", "TLKM", "UNTR"]

# ticker: (name, former_name, sector, subsector, is_soe)
ISSUERS = {
    "ACES": ("PT Aspirasi Hidup Indonesia Tbk", "PT Ace Hardware Indonesia Tbk", "Consumer Cyclicals", "Retailing", False),
    "ADMR": ("PT Adaro Minerals Indonesia Tbk", None, "Energy", "Coal", False),
    "ADRO": ("PT Alamtri Resources Indonesia Tbk", "PT Adaro Energy Indonesia Tbk", "Energy", "Coal", False),
    "AKRA": ("PT AKR Corporindo Tbk", None, "Energy", "Oil, Gas & Coal Distribution", False),
    "AMMN": ("PT Amman Mineral Internasional Tbk", None, "Basic Materials", "Metals & Minerals", False),
    "AMRT": ("PT Sumber Alfaria Trijaya Tbk", None, "Consumer Non-Cyclicals", "Food & Staples Retailing", False),
    "ANTM": ("PT Aneka Tambang Tbk", None, "Basic Materials", "Metals & Minerals", True),
    "ARTO": ("PT Bank Jago Tbk", None, "Financials", "Banks", False),
    "ASII": ("PT Astra International Tbk", None, "Industrials", "Multi-sector Holdings", False),
    "BBCA": ("PT Bank Central Asia Tbk", None, "Financials", "Banks", False),
    "BBNI": ("PT Bank Negara Indonesia (Persero) Tbk", None, "Financials", "Banks", True),
    "BBRI": ("PT Bank Rakyat Indonesia (Persero) Tbk", None, "Financials", "Banks", True),
    "BBTN": ("PT Bank Tabungan Negara (Persero) Tbk", None, "Financials", "Banks", True),
    "BMRI": ("PT Bank Mandiri (Persero) Tbk", None, "Financials", "Banks", True),
    "BRIS": ("PT Bank Syariah Indonesia Tbk", None, "Financials", "Banks", True),
    "BRPT": ("PT Barito Pacific Tbk", None, "Basic Materials", "Chemicals", False),
    "CPIN": ("PT Charoen Pokphand Indonesia Tbk", None, "Consumer Non-Cyclicals", "Food & Beverage", False),
    "CTRA": ("PT Ciputra Development Tbk", None, "Properties & Real Estate", "Real Estate Development", False),
    "ESSA": ("PT ESSA Industries Indonesia Tbk", "PT Surya Esa Perkasa Tbk", "Basic Materials", "Chemicals", False),
    "EXCL": ("PT XLSmart Telecom Sejahtera Tbk", "PT XL Axiata Tbk", "Infrastructure", "Telecommunication", False),
    "GOTO": ("PT GoTo Gojek Tokopedia Tbk", None, "Technology", "Software & IT Services", False),
    "ICBP": ("PT Indofood CBP Sukses Makmur Tbk", None, "Consumer Non-Cyclicals", "Food & Beverage", False),
    "INCO": ("PT Vale Indonesia Tbk", None, "Basic Materials", "Metals & Minerals", False),
    "INDF": ("PT Indofood Sukses Makmur Tbk", None, "Consumer Non-Cyclicals", "Food & Beverage", False),
    "INKP": ("PT Indah Kiat Pulp & Paper Tbk", None, "Basic Materials", "Paper & Forest Products", False),
    "ISAT": ("PT Indosat Tbk", None, "Infrastructure", "Telecommunication", False),
    "ITMG": ("PT Indo Tambangraya Megah Tbk", None, "Energy", "Coal", False),
    "JPFA": ("PT Japfa Comfeed Indonesia Tbk", None, "Consumer Non-Cyclicals", "Food & Beverage", False),
    "JSMR": ("PT Jasa Marga (Persero) Tbk", None, "Infrastructure", "Transportation Infrastructure", True),
    "KLBF": ("PT Kalbe Farma Tbk", None, "Healthcare", "Pharmaceuticals", False),
    "MAPA": ("PT MAP Aktif Adiperkasa Tbk", None, "Consumer Cyclicals", "Retailing", False),
    "MAPI": ("PT Mitra Adiperkasa Tbk", None, "Consumer Cyclicals", "Retailing", False),
    "MBMA": ("PT Merdeka Battery Materials Tbk", None, "Basic Materials", "Metals & Minerals", False),
    "MDKA": ("PT Merdeka Copper Gold Tbk", None, "Basic Materials", "Metals & Minerals", False),
    "MEDC": ("PT Medco Energi Internasional Tbk", None, "Energy", "Oil & Gas", False),
    "PGAS": ("PT Perusahaan Gas Negara Tbk", None, "Energy", "Oil & Gas", True),
    "PGEO": ("PT Pertamina Geothermal Energy Tbk", None, "Energy", "Alternative Energy", True),
    "PTBA": ("PT Bukit Asam Tbk", None, "Energy", "Coal", True),
    "SIDO": ("PT Industri Jamu dan Farmasi Sido Muncul Tbk", None, "Healthcare", "Pharmaceuticals", False),
    "SMGR": ("PT Semen Indonesia (Persero) Tbk", None, "Basic Materials", "Construction Materials", True),
    "SMRA": ("PT Summarecon Agung Tbk", None, "Properties & Real Estate", "Real Estate Development", False),
    "TLKM": ("PT Telkom Indonesia (Persero) Tbk", None, "Infrastructure", "Telecommunication", True),
    "TOWR": ("PT Sarana Menara Nusantara Tbk", None, "Infrastructure", "Telecommunication", False),
    "UNTR": ("PT United Tractors Tbk", None, "Industrials", "Industrial Goods", False),
    "UNVR": ("PT Unilever Indonesia Tbk", None, "Consumer Non-Cyclicals", "Household Goods", False),
}

issuers = []
for t, (name, former, sector, sub, soe) in sorted(ISSUERS.items()):
    inprog = t in PIPELINE_TICKERS
    issuers.append({
        "ticker": t, "name": name, "former_name": former, "sector_idx": sector, "subsector_idx": sub,
        "is_soe": soe, "universe_tag": ["LQ45"],
        "coverage_status": "in_progress" if inprog else "not_covered",
        "coverage_since": "2026-07-10" if inprog else None,
    })

# Documents: catalog slots for the pipeline tickers. Loader replaces with real hashes/pages.
documents = []
for t in PIPELINE_TICKERS:
    for fy in (2024, 2023):
        for dt, label in (("annual_report", "Laporan Tahunan"), ("sustainability_report", "Laporan Keberlanjutan")):
            sha = hashlib.sha256(f"{t}{dt}{fy}".encode()).hexdigest()
            documents.append({
                "doc_id": f"{t}_{'AR' if dt=='annual_report' else 'SR'}_{fy}_{sha[:8]}",
                "ticker": t, "doc_type": dt, "fiscal_year": fy, "language": "id",
                "title": f"{label} {fy}", "source_url": None, "sha256": sha,
                "page_count": None, "assurance_provider": None, "assurance_level": None, "assurance_standard": None,
            })

# Indicator taxonomy v0.1 — cross-framework mappings (GRI 2021 codes; POJK 51 annex sections; TCFD pillars)
IND = [
    # id, label, pillar, unit, type, gri, pojk51, pspk, sasb, tcfd, issb, definition, order
    ("ENV.GHG.S1", "GHG emissions — Scope 1", "E", "tCO2e", "numeric", ["305-1"], ["F.3"], ["PSPK 2 ¶29(a)(i)"], ["sector code 110a.1"], ["Metrics & Targets"], ["IFRS S2 ¶29(a)"], "Gross direct GHG emissions, consolidated boundary as disclosed.", 10),
    ("ENV.GHG.S2", "GHG emissions — Scope 2", "E", "tCO2e", "numeric", ["305-2"], ["F.3"], ["PSPK 2 ¶29(a)(i)"], ["sector code 110a.1"], ["Metrics & Targets"], ["IFRS S2 ¶29(a)"], "Indirect emissions from purchased energy; location- or market-based as disclosed.", 20),
    ("ENV.GHG.S3", "GHG emissions — Scope 3", "E", "tCO2e", "numeric", ["305-3"], ["F.3"], ["PSPK 2 ¶29(a)(i)"], [], ["Metrics & Targets"], ["IFRS S2 ¶29(a)(iii)"], "Value-chain emissions; categories covered must be noted in scope_note.", 30),
    ("ENV.GHG.INT", "GHG intensity", "E", "tCO2e / unit", "numeric", ["305-4"], ["F.3"], [], [], ["Metrics & Targets"], [], "Emissions per unit of output or revenue; denominator in scope_note.", 40),
    ("ENV.ENE.TOT", "Energy consumption within organisation", "E", "GJ", "numeric", ["302-1"], ["F.2"], [], [], [], [], "Total energy consumed inside the reporting boundary.", 50),
    ("ENV.WAT.CON", "Water consumption", "E", "megalitres", "numeric", ["303-5"], ["F.4"], [], [], [], [], "Total water consumed (withdrawal minus discharge).", 60),
    ("ENV.WST.GEN", "Waste generated", "E", "tonnes", "numeric", ["306-3"], ["F.5"], [], [], [], [], "Total waste generated, hazardous and non-hazardous.", 70),
    ("ENV.BIO.OPS", "Operations in or adjacent to protected areas", "E", None, "boolean", ["304-1"], ["F.6"], [], [], [], [], "Whether any site is in or adjacent to protected / high-biodiversity-value areas.", 80),
    ("SOC.OHS.LTIFR", "Lost-time injury frequency rate", "S", "per 1,000,000 hours", "numeric", ["403-9"], ["F.9"], [], [], [], [], "LTIFR as disclosed; denominator basis in scope_note.", 110),
    ("SOC.OHS.FAT", "Work-related fatalities", "S", "count", "numeric", ["403-9"], ["F.9"], [], [], [], [], "Employee and contractor fatalities, as disclosed.", 120),
    ("SOC.DIV.WOM", "Women in workforce", "S", "%", "numeric", ["405-1"], ["F.8"], [], [], [], [], "Share of women among total employees.", 130),
    ("SOC.COM.ENG", "Local community engagement programmes", "S", None, "boolean", ["413-1"], ["F.10"], [], [], [], [], "Formal community engagement / impact assessment disclosed.", 140),
    ("GOV.ACR.INC", "Confirmed corruption incidents", "G", "count", "numeric", ["205-3"], ["F.11"], [], [], [], [], "Number of confirmed incidents in the period.", 210),
    ("GOV.BRD.SUS", "Board-level sustainability oversight", "G", None, "boolean", ["2-12", "2-13"], ["C.1"], ["PSPK 1 ¶27"], [], ["Governance"], ["IFRS S1 ¶27"], "A named board body or director with explicit sustainability responsibility.", 220),
    ("GOV.ASR.EXT", "External assurance of sustainability report", "X", None, "categorical", ["2-5"], ["Art. 10"], [], [], [], [], "reasonable / limited / none; provider and standard recorded on the document row.", 310),
    ("X.TGT.NZ", "Net-zero or absolute reduction target disclosed", "X", None, "boolean", ["305-5"], ["F.3"], ["PSPK 2 ¶33"], [], ["Metrics & Targets"], ["IFRS S2 ¶33"], "Quantified, time-bound GHG target stated; details in commitments table.", 320),
    ("X.TKBI.ALIGN", "TKBI taxonomy alignment claim", "X", None, "categorical", [], [], [], [], [], [], "Whether the issuer claims green / transition classification under TKBI, and for what share of activity.", 330),
]
indicators = []
for row in IND:
    (iid, label, pillar, unit, vt, gri, pojk, pspk, sasb, tcfd, issb, defn, order) = row
    indicators.append({
        "indicator_id": iid, "label": label, "pillar": pillar, "unit_default": unit, "value_type": vt,
        "gri": gri, "ojk_pojk51": pojk, "ojk_pspk": pspk, "sasb": sasb, "tcfd": tcfd, "issb": issb,
        "definition": defn, "sort_order": order,
    })

# ILLUSTRATIVE observations (is_sample=true). Values are round placeholders, not extracted figures.
observations = []
def obs(t, iid, fy, num=None, text=None, boolean=None, unit=None, page=0):
    doc = next(d for d in documents if d["ticker"] == t and d["fiscal_year"] == fy and d["doc_type"] == "sustainability_report")
    observations.append({
        "obs_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{t}{iid}{fy}")),
        "ticker": t, "indicator_id": iid, "period_fy": fy,
        "value_num": num, "value_text": text, "value_bool": boolean, "unit": unit,
        "scope_note": "ILLUSTRATIVE — replace with pipeline output",
        "doc_id": doc["doc_id"], "page": page,
        "quote": "[sample row — verbatim quote populated by extraction pipeline]",
        "quote_verified": False, "extraction_method": "llm", "extraction_model": "pending",
        "confidence": None, "source_org": "SANARA", "as_of": "2026-11-03T00:00:00Z", "is_sample": True,
    })
for t in PIPELINE_TICKERS:
    obs(t, "ENV.GHG.S1", 2024, num=100000, unit="tCO2e", page=88)
    obs(t, "ENV.GHG.S2", 2024, num=50000, unit="tCO2e", page=88)
    obs(t, "SOC.OHS.LTIFR", 2024, num=0.5, unit="per 1,000,000 hours", page=102)
    obs(t, "GOV.ASR.EXT", 2024, text="limited", page=3)
    obs(t, "X.TGT.NZ", 2024, boolean=True, page=41)

methodology = [{
    "version": "0.1", "effective_from": "2026-09-01",
    "summary": "Initial six-layer disclosure-scrutiny framework: completeness vs mandate, internal consistency, assurance credibility, commitment–action gap, specificity, TKBI alignment. Tiers A–D, NR where evidence is insufficient.",
}]

LAYERS = ["completeness", "consistency", "assurance", "commitment_gap", "specificity", "taxonomy_alignment", "overall"]
assessments = []
for t in PIPELINE_TICKERS:
    for layer in LAYERS:
        assessments.append({
            "assessment_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"asmt{t}{layer}")),
            "ticker": t, "period_fy": 2024, "methodology_version": "0.1", "layer": layer,
            "tier": "NR", "score": None,
            "rationale": "Not rated. Extraction coverage below the minimum evidence threshold for methodology v0.1.",
            "status": "draft", "published_at": None,
        })

for name, data in [("issuers", issuers), ("documents", documents), ("indicators", indicators),
                   ("observations", observations), ("assessments", assessments),
                   ("methodology_versions", methodology)]:
    with open(os.path.join(OUT, f"{name}.json"), "w") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    print(name, len(data))
