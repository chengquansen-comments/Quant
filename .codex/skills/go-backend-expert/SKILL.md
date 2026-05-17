---
name: go-backend-expert
description: Use when implementing QuantSaaS Go services, Gin handlers, GORM models, cron jobs, websocket flows, auth, or module structure under internal/saas, internal/agent, internal/quant, and cmd/.
---

# QuantSaaS Go Backend Expert

## Use This Skill For

- Go module layout and package boundaries
- Gin HTTP handlers and middleware
- GORM models and AutoMigrate-first persistence
- cron, websocket, auth, and background services

## Working Rules

1. Keep schema changes inside Go structs; do not add SQL migration files.
2. Keep strategy packages free of I/O and transport imports.
3. Prefer explicit, testable services over package-global state.
4. Preserve deterministic pathways between backtest and live execution.
5. Keep websocket messages and DB state transitions auditable.

## Review Checklist

- Does the package belong in SaaS, Agent, Quant, or Strategy?
- Are GORM models the only schema source?
- Does the code avoid leaking API keys or strategy logic into Agent?
- Is the change testable with `go test ./...`?
