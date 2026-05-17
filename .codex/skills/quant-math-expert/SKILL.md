---
name: quant-math-expert
description: Use when designing or implementing QuantSaaS mathematical logic such as dimensionless signals, portfolio state formulas, Sigmoid micro engine behavior, macro DCA rules, Ghost DCA baselines, drawdown metrics, or GA fitness calculations.
---

# QuantSaaS Quant Math Expert

## Use This Skill For

- strategy formulas and state equations
- Sigmoid micro engine and macro engine math
- Ghost DCA, ROI, and drawdown calculations
- chromosome bounds and GA fitness definitions

## Working Rules

1. Read `docs/策略数学引擎.md` and `docs/进化计算引擎.md` before changing formulas.
2. Prefer ratios, weights, and log returns instead of absolute-price comparisons.
3. Keep strategy math pure and deterministic.
4. Validate formulas against compounding behavior and risk semantics.
5. Distinguish clearly between chromosome parameters and epoch-frozen spawn-point parameters.

## Review Checklist

- Is the formula dimensionless where it should be?
- Does the change preserve deterministic `Step()` behavior?
- Does the fitness logic compare strategy vs Ghost DCA correctly?
- Are drawdown penalties and fatal thresholds consistent with the docs?
