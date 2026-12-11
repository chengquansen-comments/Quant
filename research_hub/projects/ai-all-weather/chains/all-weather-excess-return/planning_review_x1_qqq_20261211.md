# AW-X X1-QQQ | Planning Formal Review v1

- decision_id: AW-X-X1-PLANNING-REVIEW-20261211-v1
- project_id: ai-all-weather
- research_chain: all-weather-excess-return
- task_id: x1-qqq
- run_id: aw-x1-qqq-fixed-v1
- evidence_commit: cd8e2be4ddf7e458e1cfa70bc4c7f878a059c1be
- result_ready_commit: 9afcb7b8a6c6f101fe160ced7c1478db86957ad4
- baseline: ERC100-M4375@1.2.0
- verdict: ACCEPTED_RESEARCH_DELIVERY / NO_QUALIFIED_STRATEGY
- main_candidate: null
- next_task: null
- scope: Planning verdict only; no production strategy change or new execution authorization.

## Acceptance

Frozen 2008-06-02--2026-11-30 window, 4,654 sessions (254 warmup). A0 baseline reproduces the 5/10/20-bp archival daily ledger with target verification. Independent recheck status PASS: 450 ledgers accounted, maximum linked attribution residual 4.3743e-14; offline replay validation PASS, 36 byte-identical files, 2 numerically identical with 3e-12 tolerance. This Planning review inspects committed records and does **not** claim to have independently rerun the computation.

## Binding candidate decisions

- A1: PROVISIONAL; equal-risk CAGR delta vs A0 +0.390 pp, 63-session paired 95% interval [-0.598,+1.401] pp; raw MDD 17.01%.
- A2: PROVISIONAL; +0.380 pp; interval [-0.188,+0.935] pp; raw MDD 16.33%.
- A3: PROVISIONAL; +0.415 pp; interval [-0.100,+0.921] pp; raw MDD 16.22%.
- A4: PROVISIONAL; +0.435 pp; interval [-0.226,+1.088] pp; raw MDD 16.08%.
- A5: REJECTED / NO_QUALIFIED_CANDIDATE; equal-risk delta -0.024 pp; raw MDD 16.13%.
- A6: DIAGNOSTIC_ONLY / STOCK_BUDGET_BOUNDARY_ONLY; raw CAGR 8.12%, raw MDD 15.57%, equal-risk delta +0.247 pp; no qualification.
- A0: RETAIN. Formal strategy candidate: null.

Primary hard gate: net CAGR must exceed same-window SPY buy-and-hold (11.3693%) AND full-sample original-risk MDD must not exceed 15.7748%. No tested route passed both. Do not conflate ex-post equal-volatility comparison with original executable risk constraint or QQQ carrier beta with independent allocation alpha. Positive point estimates with confidence intervals straddling zero remain provisional.

## Interpretation

The QQQ carrier appears to explain most of the historical positive return increment. A3/A4 relative to static A2 are too small and uncertain to validate a separate allocation contribution. QQQ's technology/growth/valuation loadings cannot be causally separated with the evidence. A4's best point estimate is insufficient for promotion. A6 suggests that changing stock-risk budget can alter the frontier, not that this alone solves the return/risk objective.

2022 simultaneous asset losses constrain a single-stock-leg hedge narrative. Do not claim gold/bonds always hedge equities, nor restart previously closed duration/gold switching or drawdown recovery parameter sweeps without a new, independently evidenced mechanism.

## Conditional next direction (not dispatched)

Proposed X2: **Return-gap and risk-budget feasibility diagnostic**, not a new strategy search. Use existing frozen daily ledgers to decompose CAGR gap to SPY, year/regime concentration, realized capital vs Euler risk contributions, and joint drawdown/tail co-movements; compare A0, A4, A6, SPY10, QQQ10, SPY40 and the already frozen capital/Euler-matched controls. Distinguish covariance allocation drag, BIL/cash drag, crisis convexity, diversification cost, and QQQ exposure. Define ex ante counterfactual upper bounds under frozen executable stock caps (50%), no leverage, and 15.7748% drawdown cap, explicitly labeling any oracle as non-tradable; quantify the minimum excess CAGR and cost/friction budget to close the 3.28pp gap. Do not optimize on known history.

Research promotion gate for any future X2 strategy proposal: independent causal or mechanistic hypothesis, one pre-registered primary candidate and credible strong controls, full cost and one-open delay, holdout or prospective evidence, paired uncertainty with multiplicity handling, and a joint return/MDD/tail-risk gate. Preserve the baseline unless formally surpassed. X2 requires a separate Planning authorization and Hub task; no automatic new task here.

## Evidence links

- [Index](https://github.com/chengquansen-comments/Quant/blob/cd8e2be4ddf7e458e1cfa70bc4c7f878a059c1be/reports/research/all-weather-excess-return/x1-qqq/evidence_index.md)
- [Candidate verdicts](https://github.com/chengquansen-comments/Quant/blob/cd8e2be4ddf7e458e1cfa70bc4c7f878a059c1be/reports/research/all-weather-excess-return/x1-qqq/candidate_verdicts.md)
- [Reproduction validation](https://github.com/chengquansen-comments/Quant/blob/cd8e2be4ddf7e458e1cfa70bc4c7f878a059c1be/reports/research/all-weather-excess-return/x1-qqq/reproduction_validation.json)
