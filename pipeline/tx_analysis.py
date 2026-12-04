"""Transition module (gpf_run.py --dataset tx): no public analysis of its own. The figures feed the Workers and Green Jobs
company pages through lib/tx/run.json; this keeps the shared pipeline's analysis step satisfied."""


def build(ctx, dmap, result, company):
    return {"company": {"ticker": company["ticker"], "name": company.get("name", company["ticker"])}, "charts": [], "headline": [], "heldBack": []}
