"""Rozvržení interiérů podle typu (x v metrech od zádi, stejně jako u karoserie). Klíče viz interier.py."""

INTERIERY = {}


def _sor12(**k):
    return [dict(podlaha=[(-1, 2.2, .72), (2.2, 12.2, .36)], kabina=10.35, typ_kabiny="bus", sed={"L": 2, "R": 2}, tyc="zluta", **k)]


INTERIERY["32tr"] = _sor12()
INTERIERY["13t"] = [
    dict(podlaha=[(0, 40, .46)], kabina=28.55, sed={"L": 1, "R": 2}),
    dict(podlaha=[(0, 40, .36)], sed={"L": 2, "R": 1}),
    dict(podlaha=[(0, 40, .46)], sed={"L": 1, "R": 2}),
    dict(podlaha=[(0, 40, .36)], sed={"L": 2, "R": 1}),
    dict(podlaha=[(0, 40, .46)], sed={"L": 1, "R": 2}),
]
