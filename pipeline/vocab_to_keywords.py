"""Green-jobs search keywords for the paid reading, built from the SANARA Green Vocabulary Library.

Writes pipeline/keywords_green.json, which keywords_en.py adds to the built-in lists for G05, G07, G08, G12, G15, G16.
Only decides which pages are sent to the model; it never decides a value. Run: python3 -I pipeline/vocab_to_keywords.py
"""
import json, re, pathlib
from collections import defaultdict
from vocab_to_terms import forms

ROOT = pathlib.Path(__file__).resolve().parent.parent
V = ROOT / "taxonomy/workers-green-jobs/vocab"
SKIP = {"direktur keberlanjutan"}          # sits in a page header of one report (147 pages)
G15_OUT = r"energy transition|transisi energi|local|lokal|business transformation|transformasi bisnis|transition plan|rencana transisi|peningkatan keterampilan"


def build():
    lib, roles = json.load(open(V / "library_terms.json")), json.load(open(V / "library_roles.json"))
    add = defaultdict(list)
    for r in lib:
        if r.get("decision") == "Drop" or r.get("use") == "Job ads" or r["kind"] in ("Role word", "Credential word"): continue
        ws = forms(r["term"]) + forms(r["id"]) + forms(r.get("id_alt", ""))
        if r["topic"] == "SANARA: green-jobs label":
            add["G05"] += ws
            add["G08"] += [w for w in ws if re.search(r"workforce|worker|pekerja|tenaga kerja|employ|talent|talenta", w, re.I)]
        if r["kind"] in ("Role title", "Unit") and not re.search(r"committee|komite", r["term"] + r["id"], re.I): add["G07"] += ws
        if r["topic"] == "SANARA: sustainability and ESG function" and r["kind"] in ("Unit", "Role title"): add["G12"] += ws
        if r["topic"] == "SANARA: workforce transition": add["G15"] += [w for w in ws if not re.search(G15_OUT, w, re.I)]
    for r in roles:
        if r["source"] == "Green Workforce Roadmap 2025": add["G07"] += [re.sub(r"\s*\([^)]*\)", "", x).strip() for x in (r["en"], r["id"])]
    add["G16"] += ["peta jalan pengembangan tenaga kerja hijau", "green workforce development roadmap", "green jobs roadmap", "Peta Okupasi"]
    return {k: sorted({w for w in v if w and w.lower() not in SKIP}, key=str.lower) for k, v in sorted(add.items())}


if __name__ == "__main__":
    out = build()
    json.dump(out, open(ROOT / "pipeline/keywords_green.json", "w"), ensure_ascii=False, indent=1)
    print({k: len(v) for k, v in out.items()})
