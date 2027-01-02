# QuantSaaS Agent Guide

MS275E 实仓接管已由用户于北京时间 2027-01-02 单独确认。按 [MS275E 独立接管与续账](runbooks/ms275e-handoff.md) 使用本版分支，核对统一入口的 account_ledger 与 receipts_current。首期已登记，禁止再次接管。检阅直接给实仓、在途、目标、净差额、参考价和金额，未成交余量只抵扣一次。没有当次交易指令不下单。

**人工调仓时点（北京时间 2027-01-01 起）。** 用户明确要求调仓、执行调仓或按计划挂单时，除非另指定时间，立即核对最新有效目标、实仓、在途与成交，在本批授权范围内直接提交，首挂无需等到 08:00。优先用已确认的建议限价，无法保持 Maker 时才按买一或卖一保护，沿用 GTX 等只挂单约束。北京时间 08:00 只撤前一自然日实际挂出的本批加密委托未成交余量，严禁撤当天新单（含 08:00 前挂出的单）。按交易所创建时间逐笔核实，使用 `tools.soxs_template.manual_crypto_expiry`。V7 到期规则不变。已提交的同批委托不得在 08:00 重复提交。单纯检阅、询问和定时任务保持只读。

## 唯一正式组合检阅

自北京时间 2026-12-31 用户指定起，手动默认「仓位检阅」与每日北京时间 05:20 检阅共用 [唯一正式策略](runbooks/official-portfolio-review.json)。北京时间 2027-01-02 用户指定 MS275E 接替 MS185EM。此后用户明确更换正式策略时，核实新版本独立登记和检阅手册后一次替换该文件，手动及每日任务自动跟随。同一时间只允许一个版本，不自动晋升、并列、合并或回退。

先读 [日常检阅规则](runbooks/official-portfolio-review.md)，在指定 Python 环境运行 `python -B -m tools.soxs_template.z8_official_review verify`，再按返回的本版手册及独立入口办理。旧版登记及其默认、并列、接管说明仅用于历史复核。其他版本仅可按要求独立对照，研究基准与独立影子观察保留，均不得给正式检阅供给目标或账户前态。禁止自动接管、改写旧账、交易与划拨。独立前态、共同收盘或本版实仓在途核对未齐，只列核实的事实和缺口。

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
