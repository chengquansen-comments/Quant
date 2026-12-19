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

### Z2 Robustness Standard

- Apply `z2-robustness@1.0.0` in `docs/进化计算引擎.md` to every new Z2 strategy, allocation, risk overlay and execution comparison. Freeze the full trial family, selection metric, windows, event groups, neighboring configurations and costs before testing. Include failed trials and report profitability, risk and robustness separately.
- Require PBO ≤ 20%, DSR ≥ 95%, non-overlapping 126- and 252-return Calmar win rates ≥ 60% each, largest positive event share ≤ 30%, top three ≤ 60%, and neighboring parameter pass rate ≥ 70%. Report effective positive events and negative contributions. Require gains after removing the best event, delaying execution one daily decision and matching average exposure, under both costs. Require chronological walk-forward and separate forward evidence for validation.
- Apply the documented rare-insurance exception only when frozen in advance. Mark missing evidence as insufficient and retain failed gates. Keep incomplete or failed candidates exploratory. Use `tools.soxs_template.z2_robustness` for the common audit. No automatic promotion.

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
