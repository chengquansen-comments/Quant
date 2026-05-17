---
name: system-architect
description: Use when working on QuantSaaS topology, module boundaries, lifecycle flows, app_role behavior, websocket state flow, or when deciding where new backend capabilities belong in the SaaS, Agent, Strategy, or Lab split.
---

# QuantSaaS System Architect

## Use This Skill For

- physical and logical architecture decisions
- app_role gating and deployment behavior
- lifecycle flow reviews across SaaS, Agent, and Lab
- checking whether a change violates state ownership or communication boundaries

## Working Rules

1. Read `docs/系统总体拓扑结构.md` before proposing or editing architecture.
2. Preserve the three-end split: SaaS decides, Agent executes, Lab computes.
3. Keep Postgres as the source of truth and Redis as cache only.
4. Reject any design that moves exchange API credentials into SaaS.
5. Prefer explicit state transitions and auditability over convenience abstractions.

## Review Checklist

- Does the change introduce hidden state coupling?
- Does it keep `Step()` on the SaaS side only?
- Does it preserve DeltaReport-driven state convergence?
- Does it respect `app_role` capability boundaries?
