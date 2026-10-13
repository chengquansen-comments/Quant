"""SOXS v12.8 frozen financial-stress hypotheses; read-only, fail-closed.

Financial source: official as-of NFCI, ANFCI, NFCICREDIT, with 2 completed
NYSE-session signal embargo. Thresholds preregistered in SOXS_V128_PRE_REGISTERED.md.
No future returns, orders, champion promotion, or fitting.
"""
from __future__ import annotations
from math import isfinite

RULES = ("NFCI_4W_TIGHTEN","ANFCI_4W_TIGHTEN","CREDIT_4W_TIGHTEN",
         "CREDIT_EARLY_SEMI_DIVERGENCE")

def _verified(x):
    if not isinstance(x,dict) or x.get("status") != "EXACT_DATE_VINTAGE_PASS":
        return None
    v=x.get("delta4")
    if v is None:return None
    try:
        v=float(v)
        return v if isfinite(v) else None
    except (TypeError,ValueError):
        return None

def evaluate(historical_factors, asof_price_features):
    nfci=_verified(historical_factors.get("NFCI"))
    anfc=_verified(historical_factors.get("ANFCI"))
    credit=_verified(historical_factors.get("NFCICREDIT"))
    rel=asof_price_features.get("soxx_rel_qqq4w")
    try:
        rel=float(rel) if rel is not None else None
        if rel is not None and not isfinite(rel): rel=None
    except (TypeError,ValueError):
        rel=None
    return {
       "NFCI_4W_TIGHTEN":nfci>=.15 if nfci is not None else None,
       "ANFCI_4W_TIGHTEN":anfc>=.20 if anfc is not None else None,
       "CREDIT_4W_TIGHTEN":credit>=.15 if credit is not None else None,
       "CREDIT_EARLY_SEMI_DIVERGENCE":
           credit>=.10 and rel<=-.03 if credit is not None and rel is not None else None,
    }
