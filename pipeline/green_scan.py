"""Green-jobs screen by keyword search: no model, no cost. Finds the work itself, since reports do not say "green jobs".

Reads every coal company's reports (text layer, page by page), searches the terms in
taxonomy/workers-green-jobs/green_terms.json, and writes lib/wgj/green_scan.json:
  per company and year, per category: pages with a hit, role hits (term with a role word within 40 characters) and topic hits,
  the terms found, and the role-hit lines with their page (the evidence a reviewer opens).

A hit says the report writes about this kind of work; it is not a headcount. Role hits are the candidates for green roles.

  python3 -I pipeline/green_scan.py [--reports reports] [--terms FILE] [--out FILE] [--tickers A,B]
"""
import argparse, glob, json, re, subprocess
from collections import defaultdict
from pathlib import Path

TERMS = Path("taxonomy/workers-green-jobs/green_terms.json"); OUT = Path("lib/wgj/green_scan.json")
COMPANIES = Path("taxonomy/workers-green-jobs/companies.json")
MAX_LINES = 40     # role-hit lines kept per company, year and category
# a role word in these sentences is not a role ("... is the main responsibility of the department", "all personnel comply with ...")
NOT_ROLE = re.compile(r"(?i)tanggung\s+jawab\s+utama|main\s+responsibility|personel\s+perusahaan|seluruh\s+personel|all\s+personnel|local\s+workers")
# bilingual reports print English and Indonesian side by side, so one role can be cut into several phrases. Phrases with the same
# content words and the same kind (person or unit) are counted as one role, shown in the form written most often.
_CODE = {"pppa": "water pollution control", "popal": "water pollution control", "pppu": "air pollution control", "poippu": "air pollution control",
         "plb3": "hazardous waste", "k3lh": "hse", "she": "hse", "hsec": "hse"}
_IDP = [(r"pencemaran air", "water pollution"), (r"pencemaran udara", "air pollution"), (r"air limbah", "water waste"), (r"pengolahan air", "water treatment"),
        (r"pengelolaan air", "water management")]
_ID = {"penanggung": "", "jawab": "", "operasional": "operation", "pengendalian": "control", "limbah": "waste", "pengolahan": "treatment",
       "pengelolaan": "management", "lingkungan": "environmental", "keberlanjutan": "sustainability"}
_UNIT = {"division", "department", "section", "team", "unit", "divisi", "departemen", "seksi", "tim", "organisasi", "organization", "sub"}
_FILL = {"and", "of", "the", "for", "in", "dan", "di", "yang", "a", "an", "person", "charge", "s", "company", "companys", "namely", "operations", "operation"}
_PERSON = {"head", "manager", "officer", "staff", "supervisor", "kepala", "manajer", "staf", "petugas", "pengawas", "penanggung", "person", "coordinator",
           "koordinator", "specialist", "spesialis", "analyst", "analis", "auditor", "auditors", "engineer", "technician", "teknisi", "superintendent"}


def role_key(phrase):
    """Content words plus the kind of role: a person (manager, officer, head of a unit) or a unit (division, department)."""
    p = phrase.lower().replace("wastewater", "water waste").replace("waste water", "water waste")
    for a, b in _IDP: p = re.sub(a, b, p)
    w = re.findall(r"[a-z0-9]+", p)
    kind = "person" if any(x in _PERSON for x in w) else "unit" if any(x in _UNIT for x in w) else "other"
    out = []
    for x in w:
        x = _CODE.get(x, _ID.get(x, x))
        out += [y for y in x.split() if y and y not in _FILL and y not in _PERSON and y not in _UNIT]
    return frozenset(out + ["<" + kind + ">"])


def rx(terms):
    """One regex for a term list: whole words/phrases; short upper-case codes (HSE, EV, EBT, 3R) are case-sensitive."""
    ci, cs = [], []
    for t in terms:
        p = re.escape(t).replace(r"\ ", r"\s+")
        (cs if (len(t) <= 5 and t.upper() == t) else ci).append(p)
    parts = []
    if ci: parts.append(r"(?i:\b(?:%s)\w*)" % "|".join(sorted(ci, key=len, reverse=True)))
    if cs: parts.append(r"\b(?:%s)\b" % "|".join(sorted(cs, key=len, reverse=True)))
    return re.compile("|".join(parts))


def pages(pdf):
    txt = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True, errors="replace").stdout
    return txt.split("\f")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--reports", default="reports"); ap.add_argument("--terms", default=str(TERMS))
    ap.add_argument("--out", default=str(OUT)); ap.add_argument("--tickers", default=""); a = ap.parse_args()
    spec = json.loads(Path(a.terms).read_text()); cats = spec["categories"]
    C = json.loads(COMPANIES.read_text())["companies"]
    coal = a.tickers.split(",") if a.tickers else [t for t, v in C.items() if v.get("industry", "Coal mining") != "Banking"]
    role = re.compile(r"(?i)\b(?:%s)s?\b" % "|".join(re.escape(w).replace(r"\ ", r"\s+") for w in sorted(spec["role_words"], key=len, reverse=True)))
    cred = re.compile(r"(?i)\b(?:%s)\w*" % "|".join(re.escape(w) for w in sorted(spec["credential_words"], key=len, reverse=True)))
    outsider = re.compile(r"(?i)\b(?:%s)\b" % "|".join(re.escape(w).replace(r"\ ", r"\s+") for w in sorted(spec["outsider_words"], key=len, reverse=True)))
    topic_only = {t.lower() for t in spec["topic_only_terms"]}
    cat_rx = {k: rx(v["terms"]) for k, v in cats.items()}
    out = {"categories": {k: {"name": v["name"], "tier": v["tier"], "terms": len(v["terms"])} for k, v in cats.items()}, "companies": {}}
    for t in sorted(coal):
        for pdf in sorted(glob.glob(f"{a.reports}/{t}_*_20??.pdf")):
            m = re.search(r"_(SR|AR)_(20\d\d)\.pdf$", pdf)
            if not m: continue
            kind, year = m.groups(); pp = pages(pdf)
            # running headers and footers repeat on many pages: ignore any line that appears on 8 or more
            seen = defaultdict(int)
            for text in pp:
                for l in {re.sub(r"[\d\s]+", " ", x).strip().lower() for x in text.splitlines()}: seen[l] += 1
            skip = {l for l, n in seen.items() if n >= 8 and l}
            res = {}
            for k, r in cat_rx.items():
                pg, cnt, found, lines, roles = set(), {"role": 0, "credential": 0, "topic": 0}, defaultdict(int), [], {}
                for i, text in enumerate(pp, 1):
                    for line in text.splitlines():
                        hs = list(r.finditer(line))
                        if not hs or re.sub(r"[\d\s]+", " ", line).strip().lower() in skip: continue
                        pg.add(i); out_line = bool(outsider.search(line)); kinds = set()
                        for h in hs:
                            term = re.sub(r"\s+", " ", h.group(0).lower()); found[term] += 1
                            lo, hi = max(0, h.start() - 40), h.end() + 40
                            rm = None if out_line else next((m for m in role.finditer(line, lo, hi)), None)
                            if rm and NOT_ROLE.search(line, lo, hi): rm = None
                            if rm and (term not in topic_only or role.search(h.group(0))):
                                kind = "role"
                                # the role as written: from the term to the role word beside it
                                phrase = re.sub(r"\s+", " ", line[min(h.start(), rm.start()):max(h.end(), rm.end())]).strip(" .,;:()-•").lower()
                                e = roles.setdefault(phrase, {"role": phrase, "mentions": 0, "pages": set()}); e["mentions"] += 1; e["pages"].add(i)
                            elif cred.search(line, lo, hi): kind = "credential"
                            else: kind = "topic"
                            cnt[kind] += 1; kinds.add(kind)
                        k_ = "role" if "role" in kinds else "credential" if "credential" in kinds else None
                        if k_ and sum(1 for l in lines if l["kind"] == k_) < MAX_LINES // 2:
                            lines.append({"page": i, "kind": k_, "text": re.sub(r"\s+", " ", line).strip()[:220]})
                merged = {}
                for e in roles.values():
                    k_ = role_key(e["role"]) or frozenset([e["role"]])
                    m_ = merged.setdefault(k_, {"role": e["role"], "mentions": 0, "pages": set(), "forms": {}})
                    m_["mentions"] += e["mentions"]; m_["pages"] |= e["pages"]; m_["forms"][e["role"]] = e["mentions"]
                    # shown as the form written most often; on a tie the shorter one (seam fragments are longer)
                    m_["role"] = min(m_["forms"], key=lambda f: (-m_["forms"][f], len(f)))
                rl = sorted(({"role": e["role"], "mentions": e["mentions"], "pages": sorted(e["pages"])[:8], "forms": sorted(e["forms"])}
                             for e in merged.values()), key=lambda x: -x["mentions"])
                res[k] = {"pages": len(pg), "distinctRoles": len(rl), "roleHits": cnt["role"], "credentialHits": cnt["credential"], "topicHits": cnt["topic"],
                          "roles": rl[:40], "terms": dict(sorted(found.items(), key=lambda x: -x[1])[:15]), "lines": lines}
            out["companies"].setdefault(t, {})[year] = {"doc": f"{kind} {year}", "pages": len(pp), "categories": res}
            print(f"{t} {year} ({len(pp)} pages): " + ", ".join(f"{k} {v['distinctRoles']}r/{v['credentialHits']}c/{v['pages']}p" for k, v in res.items()))
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
