# QuantSaaS Agent Guide

## Scope

Use only the three design documents in `docs/` as implementation truth:

- `docs/系统总体拓扑结构.md`
- `docs/策略数学引擎.md`
- `docs/进化计算引擎.md`

Anything not defined there stays out of scope.

## Temporary Git Worktrees

- Use the main checkout by default. Create a temporary worktree only when a task needs isolation or parallel development.
- Place every new temporary worktree under `F:\Quant-Worktrees\<task-name>`, including agent-created worktrees. Do not create project copies at the root of H:. If F: is unavailable, pause worktree creation and report the issue.
- Before creating a worktree, run `git worktree list`, check for an existing suitable checkout and confirm available space. Record the task, branch and path.
- At task completion, preserve research evidence, commits and unpublished files. Check staged, unstaged, untracked and ignored files, active users and detached commits. Keep any worktree with unresolved work or uncertain ownership.
- Remove only confirmed idle, clean worktrees with `git worktree remove` after verifying that all results and history remain accessible. Never force removal or delete branches as part of routine cleanup. Verify with `git worktree list`.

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
