"""Turn the SANARA Green Vocabulary Library into search terms for the green-jobs screen.

Reads taxonomy/workers-green-jobs/vocab/library_terms.json (both languages) and writes
taxonomy/workers-green-jobs/green_terms_library.json in the same shape as green_terms.json, so pipeline/green_scan.py can
run on either file. Library topic areas are grouped into the screen's existing categories, plus one category for
green-potential terms (World Bank sense), which is reported separately from green.

  Green           -> its category's terms
  Green-potential -> category "green_potential"
  Topic-only      -> its category's terms and topic_only_terms (never marks a role on its own)
  Role / credential words (both languages) -> role_words / credential_words
Outsider words are kept from green_terms.json. Terms marked Drop, and terms for job ads only (single generic words that flood report text), are left out; ESCO skills can be left out
with --no-esco.

  python3 -I pipeline/vocab_to_terms.py [--no-esco]
"""
import argparse, json, re
from pathlib import Path

LIB = Path("taxonomy/workers-green-jobs/vocab/library_terms.json"); OLD = Path("taxonomy/workers-green-jobs/green_terms.json")
OUT = Path("taxonomy/workers-green-jobs/green_terms_library.json")
CAT = {"Environmental knowledge": "environment", "Environmental regulations and compliance": "environment", "Environmental certifications": "environment",
       "Environmental software": "environment", "GHG reduction and pollution reduction & removal": "pollution_waste_water",
       "Recycling and reuse of waste and materials": "pollution_waste_water", "Natural resource conservation": "land_biodiversity",
       "Agriculture, forestry and fish production": "land_biodiversity", "Energy efficiency": "energy_emissions",
       "Climate change common terms": "energy_emissions", "Clean energy": "renewables", "Low-carbon mobility": "green_industry",
       "Low-polluting construction": "green_industry", "Repair": "green_potential", "SANARA: green-jobs label": "label",
       "SANARA: sustainability and ESG function": "sustainability_esg", "SANARA: workforce transition": "transition_workforce",
       "SANARA: green industry output": "green_industry"}


def forms(s):
    """Searchable forms of one wording: 'limbah / sampah' -> both; 'K3L (HSE)' -> 'K3L', 'HSE'; long parentheses dropped."""
    s = re.sub(r"\s*\(also means[^)]*\)", "", s or "")
    out = []
    for part in re.split(r"\s+/\s+|;\s*", s or ""):
        m = re.match(r"^(.*?)\s*\(([^)]*)\)\s*$", part)
        if m:
            out.append(m.group(1))
            if len(m.group(2)) <= 12: out.append(m.group(2))
        else: out.append(part)
    return [x.strip() for x in out if len(x.strip()) >= 2]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--no-esco", action="store_true"); a = ap.parse_args()
    old = json.loads(OLD.read_text()); lib = json.loads(LIB.read_text())
    cats = {k: {"name": v["name"], "tier": v["tier"], "terms": []} for k, v in old["categories"].items()}
    cats["green_potential"] = {"name": "Green-potential work (World Bank sense)", "tier": "Potential", "terms": []}
    role, cred, topic = [], [], []
    for r in lib:
        if r.get("decision") == "Drop" or r.get("use") == "Job ads" or (a.no_esco and r["source"].startswith("ESCO")): continue
        ws = forms(r["term"]) + forms(r["id"]) + forms(r.get("id_alt", ""))
        if r["kind"] == "Role word": role += ws; continue
        if r["kind"] == "Credential word": cred += ws; continue
        k = "green_potential" if r["strength"] == "Green-potential" else CAT.get(r["topic"], "environment")
        cats[k]["terms"] += ws
        if r["strength"] == "Topic-only": topic += ws
    dedup = lambda xs: sorted({x.lower(): x for x in xs}.values(), key=str.lower)
    for v in cats.values(): v["terms"] = dedup(v["terms"])
    spec = {"_about": "Generated from the SANARA Green Vocabulary Library by pipeline/vocab_to_terms.py. Edit the library, not this file. "
                      + old["_about"].split(". ", 1)[1],
            "role_words": dedup(role + old["role_words"]), "categories": cats, "credential_words": dedup(cred + old["credential_words"]),
            "topic_only_terms": dedup(topic + old["topic_only_terms"]), "outsider_words": old["outsider_words"]}
    OUT.write_text(json.dumps(spec, ensure_ascii=False, indent=1))
    print({k: len(v["terms"]) for k, v in cats.items()}, "role", len(spec["role_words"]), "cred", len(spec["credential_words"]), "topic-only", len(spec["topic_only_terms"]))


if __name__ == "__main__":
    main()
