"""Green-jobs screen by keyword search: no model, no cost. Finds the work itself, since reports do not say "green jobs".

Reads every coal company's reports (text layer, page by page), searches the terms in
taxonomy/workers-green-jobs/green_terms.json, and writes lib/wgj/green_scan.json:
  per company and year, per category: pages with a hit, role hits (term with a role word within 40 characters) and topic hits,
  the terms found, and the role-hit lines with their page (the evidence a reviewer opens).

A hit says the report writes about this kind of work; it is not a headcount. Role hits are the candidates for green roles.

  python3 -I pipeline/green_scan.py [--reports reports]
"""
import argparse, glob, json, re, subprocess
from collections import defaultdict
from pathlib import Path

TERMS = Path("taxonomy/workers-green-jobs/green_terms.json"); OUT = Path("lib/wgj/green_scan.json")
COMPANIES = Path("taxonomy/workers-green-jobs/companies.json")
MAX_LINES = 40     # role-hit lines kept per company, year and category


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
    ap = argparse.ArgumentParser(); ap.add_argument("--reports", default="reports"); a = ap.parse_args()
    spec = json.loads(TERMS.read_text()); cats = spec["categories"]
    C = json.loads(COMPANIES.read_text())["companies"]
    coal = [t for t, v in C.items() if v.get("industry", "Coal mining") != "Banking"]
    # role words match whole words only ("analis" must not match "analisis"); stems ending in a hyphen-free prefix are listed in full
    role = re.compile(r"(?i)\b(?:%s)\b" % "|".join(re.escape(w) + (r"\w*" if w in ("competenc", "certif") else "") for w in sorted(spec["role_words"], key=len, reverse=True))); cat_rx = {k: rx(v["terms"]) for k, v in cats.items()}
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
                pg, rolehits, topichits, found, lines = set(), 0, 0, defaultdict(int), []
                for i, text in enumerate(pp, 1):
                    for line in text.splitlines():
                        hs = list(r.finditer(line))
                        if not hs or re.sub(r"[\d\s]+", " ", line).strip().lower() in skip: continue
                        pg.add(i); near = 0
                        for h in hs:
                            found[re.sub(r"\s+", " ", h.group(0).lower())] += 1
                            # a role word inside the term or within 40 characters either side of it
                            if role.search(line[max(0, h.start() - 40):h.end() + 40]): near += 1
                        rolehits += near; topichits += len(hs) - near
                        if near and len(lines) < MAX_LINES: lines.append({"page": i, "text": re.sub(r"\s+", " ", line).strip()[:220]})
                res[k] = {"pages": len(pg), "roleHits": rolehits, "topicHits": topichits,
                          "terms": dict(sorted(found.items(), key=lambda x: -x[1])[:15]), "lines": lines}
            out["companies"].setdefault(t, {})[year] = {"doc": f"{kind} {year}", "pages": len(pp), "categories": res}
            print(f"{t} {year} ({len(pp)} pages): " + ", ".join(f"{k} {v['roleHits']}/{v['pages']}p" for k, v in res.items()))
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
