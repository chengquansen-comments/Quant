# QuantSaaS Project Constitution

## Single Source of Truth

Current feature work is governed only by these three design documents in `docs/`:

1. `docs/系统总体拓扑结构.md`
2. `docs/策略数学引擎.md`
3. `docs/进化计算引擎.md`

If a behavior is not defined in those documents, it does not enter implementation.

## Working Order

1. For strategy or backtest work, read the relevant strategy and evolution documents first.
2. For Go backend work, keep GORM code-first and use AutoMigrate only.
3. For price-related math, prefer dimensionless expressions such as ratios or log returns.
4. Preserve the SaaS / Strategy / Agent boundary and do not add speculative abstractions.

## Core Constraints

1. Every strategy design must preserve a defensible compounding path.
2. Backtest and live trading must call the same `Step()` implementation.
3. `Step()` executes only on the SaaS side.
4. Strategy packages must not perform network, database, or file I/O.
5. Exchange API keys may only exist in `config.agent.yaml`.

## Code Map

- `cmd/saas/`: SaaS process entrypoint and lifecycle bootstrapping
- `cmd/agent/`: LocalAgent process entrypoint
- `internal/saas/`: SaaS application services, API, persistence, cron, websocket
- `internal/agent/`: LocalAgent config, exchange integration, websocket client
- `internal/strategy/`: strategy-facing shared interfaces and registration helpers
- `internal/strategies/[strategy-name]/`: concrete strategy implementation with pure `Step()`
- `internal/quant/`: reusable quantitative math, state structs, and engine helpers
- `internal/adapters/backtest/`: backtest adapter that drives the same strategy `Step()`

## Validation Commands

- `go list ./...`
- `go test ./...`
