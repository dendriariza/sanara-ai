"""Score the roles the green-jobs screen found with ESCO's green share.

Each distinct role in lib/wgj/green_scan.json is matched to the nearest ESCO occupation by word overlap with the occupation's
labels (preferred and alternative), after translating common Indonesian role words. A match below MIN_SCORE is left unmatched.
ESCO's green share (the share of an occupation's skills ESCO labels green) then gives the tier:
  core green  >= 0.6      greening  0.2 to 0.6      green elements  < 0.2
Writes lib/wgj/esco_roles.json. Matches are SANARA's and are not reviewed; units (a department, a division) are matched to
the occupation of the person who would lead or staff them.

  python3 -I pipeline/esco_match.py [--scan FILE] [--out FILE]
"""
import argparse, csv, json, re
from collections import defaultdict
from pathlib import Path

SCAN = Path("lib/wgj/green_scan.json"); ESCO = Path("taxonomy/workers-green-jobs/esco/occupations_green_share.csv")
OUT = Path("lib/wgj/esco_roles.json")
MIN_SCORE = 0.5
ID_EN = {"manajer": "manager", "kepala": "head", "pengawas": "supervisor", "petugas": "officer", "staf": "staff", "ahli": "expert", "auditor": "auditor",
         "energi": "energy", "lingkungan": "environmental", "hidup": "", "limbah": "waste", "air": "water", "pengendalian": "control",
         "pencemaran": "pollution", "udara": "air", "reklamasi": "reclamation", "rehabilitasi": "rehabilitation", "keberlanjutan": "sustainability",
         "divisi": "division", "departemen": "department", "seksi": "section", "penanggung": "", "jawab": "officer", "pengolahan": "treatment",
         "teknik": "engineer", "tambang": "mine", "konservasi": "conservation", "pemantauan": "monitoring", "pengelolaan": "management"}
CODES = {"popal": "water pollution control officer", "pppa": "water pollution control officer", "pppu": "air pollution control officer",
         "poippu": "air pollution control officer", "plb3": "hazardous waste officer", "popa": "water treatment operator",
         "k3lh": "health safety environment officer", "hse": "health safety environment officer", "she": "health safety environment officer",
         "esg": "sustainability"}
UNIT = {"division": "manager", "department": "manager", "section": "manager", "team": "specialist", "unit": "officer", "committee": "manager"}
STOP = {"and", "of", "the", "for", "in", "dan", "di", "&", "a", "head", "staff", "chief", "senior", "junior", "person", "charge", "s"}
# frequent mining roles worded differently from ESCO: matched by rule, before the word-overlap match. ESCO has no occupation for
# mine reclamation or rehabilitation; those roles go to environmental mining engineer, the closest, and are flagged.
RULES = [(r"energy audit|auditor energ|energy assess", "energy assessor"), (r"energy manag|manajer energ|manajemen energ", "energy manager"),
         (r"iso 14001|environmental audit|lead auditor", "environmental programme coordinator"),
         (r"reclam|reklamasi|rehabilit|revegetat|post.?mining|pasca ?tambang|nursery|pembibitan", "environmental mining engineer"),
         (r"hazardous waste|limbah b3|plb3", "hazardous waste technician"), (r"waste ?water|air limbah|water treatment|pengolahan air|popa\b", "wastewater treatment operator"),
         (r"water pollution|pencemaran air|pppa|popal", "environmental technician"), (r"air pollution|pencemaran udara|pppu|poippu", "environmental technician"),
         (r"environmental monitor|pemantauan lingkungan", "environmental technician"), (r"sustainability report", "corporate social responsibility manager"),
         (r"biodivers|keanekaragaman|conservation|konservasi", "conservation scientist"), (r"waste manag|pengelolaan limbah", "waste management officer")]
DOMAIN = {"energy", "environmental", "environment", "waste", "water", "pollution", "reclamation", "rehabilitation", "sustainability", "biodiversity",
          "conservation", "emission", "carbon", "climate", "solar", "renewable", "recycling", "hazardous"}
TIERS = [(0.6, "Core green"), (0.2, "Greening"), (0.0, "Green elements")]


def words(s):
    s = s.lower()
    for k, v in CODES.items(): s = re.sub(rf"\b{k}\b", v, s)
    out = []
    for w in re.findall(r"[a-z]+", s):
        w = ID_EN.get(w, w)
        out += [x for x in w.split() if x]
    out = [UNIT.get(w, w) for w in out]
    return [re.sub(r"(ies)$", "y", re.sub(r"(?<=[a-z]{3})s$", "", w)) for w in out if w not in STOP and len(w) > 2]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--scan", default=str(SCAN)); ap.add_argument("--out", default=str(OUT)); a = ap.parse_args()
    occ = []
    for r in csv.DictReader(ESCO.open(encoding="utf-8")):
        labels = [r["label"]] + [x for x in r["alt_labels"].split(" | ") if x]
        occ.append({"code": r["code"], "label": r["label"], "share": float(r["green_share"] or 0), "sets": [set(words(l)) for l in labels]})
    idf = defaultdict(int)
    for o in occ:
        for w in set().union(*o["sets"]): idf[w] += 1
    wt = lambda w: 1 / (1 + idf.get(w, 0)) ** 0.5
    scan = json.loads(Path(a.scan).read_text()); out = {}
    for t, ys in scan["companies"].items():
        y = max(ys); rows = []
        for cat, c in ys[y]["categories"].items():
            for r in c["roles"]:
                q = set(words(r["role"]))
                if not q: continue
                best, bs, how = None, 0, "words"
                rule = next((lab for pat, lab in RULES if re.search(pat, r["role"])), None)
                if rule: best, bs, how = next(o for o in occ if o["label"] == rule), 1.0, "rule"
                dom = q & DOMAIN
                for o in ([] if rule else occ):
                    for s in o["sets"]:
                        inter = q & s
                        if not inter or (dom and not inter & dom): continue
                        sc = sum(wt(w) for w in inter) / sum(wt(w) for w in q | s)
                        if sc > bs: best, bs = o, sc
                tier = next(n for lim, n in TIERS if best and best["share"] >= lim) if best and bs >= MIN_SCORE else None
                rows.append({"role": r["role"], "category": cat, "pages": r["pages"], "esco": best["label"] if tier else None, "escoCode": best["code"] if tier else None,
                             "greenShare": round(best["share"], 2) if tier else None, "match": round(bs, 2), "by": how if tier else None, "tier": tier,
                             "flag": "ESCO has no mine reclamation occupation; closest used" if tier and best["label"] == "environmental mining engineer" else None})
        out[t] = {"year": y, "roles": sorted(rows, key=lambda x: -(x["greenShare"] or -1))}
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1))
    n = sum(len(v["roles"]) for v in out.values()); m = sum(1 for v in out.values() for r in v["roles"] if r["tier"])
    print(f"{m} of {n} roles matched to an ESCO occupation")
    for k in ("Core green", "Greening", "Green elements"): print(f"  {k}: {sum(1 for v in out.values() for r in v['roles'] if r['tier'] == k)}")


if __name__ == "__main__":
    main()
