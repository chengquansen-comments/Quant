"""SOXS v12.7: research-only frozen structural precursors.

Uses exclusively as-of SOXS, SOXX, QQQ price features from frozen v9.7-FP,
and already qualified official monthly ALFRED v12.6 boolean flags.
UNKNOWN remains None (not False). No trading, fitting, thresholds search,
risk-label access, or champion activation.
"""
from math import isfinite

RULES = (
    "SEMIS_RELATIVE_WEAK4",
    "SEMIS_DECISIVE_MA_BREAK",
    "SEMIS_WEAK_WHILE_NASDAQ_UP",
    "BROAD_CONFIRMATION",
    "SOXS_UP10_5D",
    "SOXS_VOL20_GE8",
    "SEMI_LEAD_DIVERGENCE",
    "SYSTEMIC_COMPOSITE",
    "RATE_FALL_AND_SEMIS_WEAK",
    "VIX30_AND_SEMIS_WEAK",
)

def _known(f, *keys):
    return all(f.get(k) is not None and isfinite(float(f[k])) for k in keys)

def evaluate(feature, macro):
    """Evaluate all frozen hypotheses; missing information fails closed as None.

    Thresholds were registered before the v12.7 outcome evaluation;
    signal execution is next open; historical performance is in a separate
    offline research package, never used inside this module.
    """
    f = feature
    flag = {k: None for k in RULES}
    if _known(f, "soxx_rel_qqq4w"):
        flag["SEMIS_RELATIVE_WEAK4"] = f["soxx_rel_qqq4w"] <= -.04
    if _known(f, "soxx_vs_ma10"):
        flag["SEMIS_DECISIVE_MA_BREAK"] = f["soxx_vs_ma10"] <= -.05
    if _known(f, "soxx_rel_qqq4w", "qqq_vs_ma10"):
        flag["SEMIS_WEAK_WHILE_NASDAQ_UP"] = (
            f["soxx_rel_qqq4w"] <= -.04 and f["qqq_vs_ma10"] > 0
        )
    if _known(f, "soxx_vs_ma10", "qqq_vs_ma10"):
        flag["BROAD_CONFIRMATION"] = (
            f["soxx_vs_ma10"] <= -.05 and f["qqq_vs_ma10"] <= -.02
        )
    if _known(f, "soxs_ret5"):
        flag["SOXS_UP10_5D"] = f["soxs_ret5"] >= .10
    if _known(f, "soxs_vol20"):
        flag["SOXS_VOL20_GE8"] = f["soxs_vol20"] >= .08
    if _known(f, "soxx_rel_qqq4w", "soxx_vs_ma10", "qqq_vs_ma10"):
        flag["SEMI_LEAD_DIVERGENCE"] = (
            f["soxx_rel_qqq4w"] <= -.03
            and f["soxx_vs_ma10"] < 0
            and f["qqq_vs_ma10"] > 0
        )
    if _known(f, "soxx_vs_ma10", "qqq_vs_ma10", "soxs_ret5"):
        flag["SYSTEMIC_COMPOSITE"] = (
            f["soxx_vs_ma10"] <= -.03
            and f["qqq_vs_ma10"] < 0
            and f["soxs_ret5"] >= .10
        )
    if _known(f, "soxx_rel_qqq4w") and macro.get("YIELD_FALL30") is not None:
        flag["RATE_FALL_AND_SEMIS_WEAK"] = (
            macro["YIELD_FALL30"] is True
            and f["soxx_rel_qqq4w"] <= -.03
        )
    if _known(f, "soxx_vs_ma10") and macro.get("VIX_HIGH30") is not None:
        flag["VIX30_AND_SEMIS_WEAK"] = (
            macro["VIX_HIGH30"] is True
            and f["soxx_vs_ma10"] < 0
        )
    return flag
