"""Climate and Emissions: the analysis layer (placeholder until the first pilot run has been reviewed)."""
import re

LENSES = [("investor", "Investor", "How exposed is the business to the move away from coal?"),
          ("sustainability", "Sustainability", "Are emissions and energy use falling, and against what target?"),
          ("disclosure", "Disclosure quality", "How far do the reports agree with themselves and with each other?")]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def build(ctx, dmap, result, company):
    rows, top = ctx["rows"], ctx["top"]
    docs = {k: tuple(v) for k, v in (company.get("documents") or {}).items()}
    d = result["run"]["combined"]
    return {"company": {"ticker": company["ticker"], "name": company["name"], "industry": company.get("industry", "")},
            "years": [min((y for (dp, y), r in rows.items() if r["primary"] and y >= 2020), default=top), top],
            "updated": f"{int(d[8:10])} {MONTHS[int(d[5:7]) - 1]} {d[:4]}", "definitions": result["run"]["definitions"],
            "lenses": [{"key": k, "name": n, "question": q, "charts": []} for k, n, q in LENSES], "headline": [], "charts": [], "bonds": [], "heldBack": [],
            "documents": [{"label": docs.get(r["label"], (r["label"],))[0], "url": docs.get(r["label"], (None, None))[1], "pages": r["pagesRead"]} for r in result["runs"]]}
