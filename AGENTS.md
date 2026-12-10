# QuantSaaS Agent Guide

## Scope

Use only the three design documents in `docs/` as implementation truth:

- `docs/系统总体拓扑结构.md`
- `docs/策略数学引擎.md`
- `docs/进化计算引擎.md`

Anything not defined there stays out of scope.

## Workflow Rules

1. Strategy and backtest work starts by reading the relevant docs.
2. Go persistence stays GORM code-first with AutoMigrate only.
3. Price math prefers ratios and log returns over absolute price comparisons.
4. Keep the SaaS / Strategy / Agent boundary intact; no premature decoupling.
5. New strategy research must create a new strategy package, research tool, or explicit variant; do not modify historical strategy packages in place.

## GitHub and ChatGPT Delivery

- Deliver all Quant work products through GitHub and the ChatGPT conversation. This applies to code, research reports, backtests, visualizations, and reproducibility materials.
- Publish each deliverable to the designated GitHub repository or its authorized artifact storage. Link to a pinned commit, pull request, release, or artifact. For a multi-file delivery, provide a GitHub index that links to the individual outputs.
- In ChatGPT, summarize the outcome, provide clickable GitHub artifact links, and present interactive material directly in the conversation. Deliver a hosted or standalone HTML report when the user requests that format. Treat local workspace paths as supplementary references.
- Verify that the links resolve with the intended access and open the correct version before marking the delivery complete. If a GitHub publication or link check is blocked, state the blocker and identify the pending deliverable in ChatGPT.

## Non-Negotiables

1. Strategy design must preserve compounding logic.
2. Live and backtest share one `Step()` implementation.
3. `Step()` runs only inside SaaS.
4. Strategy code performs no network, database, or file I/O.
5. API keys live only in `config.agent.yaml`.
6. Researching a new strategy must not change historical strategies' default parameters, runtime state, or `Step()` behavior unless the user explicitly asks for a migration of that existing strategy.

## Directory Responsibilities

- `cmd/saas/`: boot and shutdown of the SaaS app
- `cmd/agent/`: boot and shutdown of the LocalAgent app
- `internal/saas/`: transport, auth, storage, cron, evolution, instance lifecycle
- `internal/agent/`: local execution runtime and exchange connectivity
- `internal/strategy/`: shared strategy contracts
- `internal/strategies/[strategy-name]/`: strategy implementation details
- `internal/quant/`: pure math and portfolio logic
- `internal/adapters/backtest/`: simulation path for `Step()`

## Verification

- `go list ./...`
- `go test ./...`
