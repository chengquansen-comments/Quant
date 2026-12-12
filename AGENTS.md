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

## Non-Negotiables

1. Strategy design must preserve compounding logic.
2. Live and backtest share one `Step()` implementation.
3. `Step()` runs only inside SaaS.
4. Strategy code performs no network, database, or file I/O.
5. API keys live only in `config.agent.yaml`.
6. Researching a new strategy must not change historical strategies' default parameters, runtime state, or `Step()` behavior unless the user explicitly asks for a migration of that existing strategy.

### Z2 Position Reviews and Order Reports

- In the proposed-order table, show the estimated order notional in USDT as quantity multiplied by limit price. Include the estimate for each proposed V7 limit stage.
- In position reviews and execution reports, show each relevant order's executed quantity, cumulative filled notional in USDT, and outstanding quantity and estimated outstanding notional. Use the exchange's cumulative quote amount or sum verified fills. Use zero for confirmed unfilled orders and mark an unverified amount as pending. Include Z2 orders that reached a terminal state since the last review and state the review interval.
- In batch totals, count each execution once across the original and replacement order IDs. Keep the estimated outstanding notional based on the current order's limit price distinct from realized fill amounts.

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
