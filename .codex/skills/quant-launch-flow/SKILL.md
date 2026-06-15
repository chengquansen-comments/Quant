---
name: quant-launch-flow
description: "Use when taking QuantSaaS changes through the standard launch / 上线流程: strategy template launch, registry and manifest wiring, local SaaS rebuild or restart, UI visibility checks, `scripts/check-strategy-template.ps1`, `scripts/quantsaas-service.ps1`, or deciding whether a QuantSaaS change can be declared 上线完成."
---

# QuantSaaS Standard Launch Flow

## Ground Rules

Treat these three documents as implementation truth:

- `docs/系统总体拓扑结构.md`
- `docs/策略数学引擎.md`
- `docs/进化计算引擎.md`

Use `docs/策略模板上线流程.md` and `runbooks/策略模板上线流程.md` only as procedural launch references. Do not treat them as new strategy math truth.

Keep the project non-negotiables in force:

- Live, backtest, and GA must share one `Step()` implementation.
- `Step()` runs only inside SaaS.
- Strategy packages perform no network, database, file, clock, or exchange I/O.
- Price math prefers ratios, weights, log returns, z-scores, and percent changes over absolute price comparisons.
- New strategy research must not modify historical strategy packages, default params, runtime state, or `Step()` behavior in place. Create a new strategy package, research tool, or explicit variant unless the user explicitly requests migration of an existing strategy.
- GORM AutoMigrate is the schema path; do not add SQL migration files.
- Exchange API keys live only in `config.agent.yaml`.
- Never declare "上线完成" until the relevant gates below pass, or explicitly say which gates were not run.

## First Pass

1. Read `AGENTS.md` and the three truth docs before strategy, backtest, GA, or runtime-boundary changes.
2. Classify the launch:
   - Strategy template launch: new or changed package under `internal/strategies/[name]/`.
   - Runtime SaaS launch: backend/frontend/config change that needs local `bin/quantsaas.exe` refresh.
   - Agent-sensitive launch: any change touching `internal/agent`, exchange connectivity, WebSocket auth, or `config.agent.yaml`.
3. Inspect the existing code path before editing. Prefer `rg` and CodeGraph; follow current registry, manifest, and service-script patterns.
4. Check the worktree before risky operations. Preserve user changes and avoid unrelated refactors.

## Strategy Template Launch

For a new or changed strategy template:

- Ensure the design has been added to `docs/策略数学引擎.md` before implementation. If behavior is not specified there, stop and update the design first.
- Keep historical strategy packages untouched during new-strategy research. Shared backtest, GA, or registry infrastructure may be changed only when necessary and must preserve existing strategy behavior under launch gates.
- Keep the strategy package self-contained under `internal/strategies/[strategy-name]/` with the expected files: `manifest.go`, `params.go`, `state.go`, `step.go`, and focused tests.
- Keep `manifest.go` as the frontend and capability metadata source: title, color, exchange, pairs, spot/evolution support, and stable `StrategyConfigKey`.
- Wire behavior through `internal/saas/strategyregistry/registry.go`. Prefer adding or updating one registry `Entry` over manually patching SaaS, instance, API, epoch, or frontend dispatch tables.
- If GA is supported, ensure the Evolvable factory exists, `StrategyID()` matches the manifest ID, and the ParamPack key matches `StrategyConfigKey`.
- Confirm backtest, live tick, and GA evaluation all call the same strategy `Step()`.

Use the targeted gate while still iterating:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File H:\Quant\scripts\check-strategy-template.ps1 -StrategyID <strategy-id>
```

Use the full gate before claiming code readiness:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File H:\Quant\scripts\check-strategy-template.ps1 -StrategyID <strategy-id> -Full
```

Use the full restart gate before claiming UI visibility, instance creation, evolution availability, or local launch completion:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File H:\Quant\scripts\check-strategy-template.ps1 -StrategyID <strategy-id> -Full -RestartLocal
```

The full gate runs `go list ./...`, `go test ./...`, and `npm.cmd --prefix web-frontend run build`. The restart gate stops local SaaS, rebuilds frontend and `bin/quantsaas.exe`, starts the new SaaS, verifies process freshness, and checks local `strategy_templates`.

## Runtime SaaS Launch

Use project scripts for local SaaS. Do not naked-run `.\bin\quantsaas.exe`; it will miss required runtime env such as `JWT_SECRET`, `DATABASE_DSN`, and `REDIS_ADDRESS`.

The stable local URL is:

```text
http://127.0.0.1:8080
```

For a careful local cutover:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\quantsaas-service.ps1 -Action status
npm.cmd --prefix web-frontend run build
go build -o .\bin\quantsaas-candidate.exe .\cmd\saas
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\quantsaas-service.ps1 -Action stop
Copy-Item .\bin\quantsaas.exe .\bin\quantsaas.prev.exe -Force
Copy-Item .\bin\quantsaas-candidate.exe .\bin\quantsaas.exe -Force
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\quantsaas-service.ps1 -Action start -NoBrowser
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\quantsaas-service.ps1 -Action status
Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8080/ -TimeoutSec 3
```

For a faster local rebuild when downtime is acceptable:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\quantsaas-service.ps1 -Action stop
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\quantsaas-service.ps1 -Action start -Rebuild -NoBrowser
```

Remember: `start -Rebuild` does not rebuild an already-running service; stop first.

## Agent-Sensitive Launch

For changes touching Agent or real exchange execution:

- Verify API keys remain only in `config.agent.yaml`.
- Do not copy keys into SaaS config, DB rows, Redis, logs, HTTP responses, tests, or docs.
- SaaS owns decisions and pending execution records; Agent only logs in, keeps `/ws/agent`, executes received `TradeCommand`, and reports `DeltaReport`.
- If a task would touch a real exchange account or production service, get explicit user confirmation before starting the Agent or sending live orders.

## Post-Launch Checks

For local SaaS freshness:

```powershell
Get-Process -Name quantsaas | Select-Object Id,Path,StartTime
Get-Item .\bin\quantsaas.exe | Select-Object FullName,Length,LastWriteTime
Get-Content .\logs\quantsaas.err.log -Tail 80
Get-Content .\logs\quantsaas.out.log -Tail 80
```

For strategy template visibility, prefer the launch script's built-in DB check. If manual inspection is needed, the local DB is usually:

```text
H:/Quant/data/local/quantsaas.db
```

Confirm the relevant UI and runtime paths:

- `/templates` shows the template.
- `/instances/new` can select the template.
- `/evolution` can select the template when evolution is supported.
- A small-window backtest or test instance creation does not return `unsupported strategy`.

## Common Failures

- Stale binary while local SaaS is running: rerun the strategy gate with `-Full -RestartLocal`.
- `jwt.secret is required`: start through `scripts/quantsaas-service.ps1`, not the bare exe.
- Template exists in code but not UI: check registry entry, manifest metadata, local DB tombstone, rebuilt frontend, and service freshness.
- Instance creation fails with `unsupported strategy`: registry behavior is incomplete or does not cover default params, decode, spawn point, live step, or backtest dispatch.
- Evolution page is missing the strategy: confirm manifest evolution support, ParamPack key, Evolvable factory, and engine registration.

## Completion Report

When finishing a launch task, report:

- The strategy ID or runtime surface launched.
- The exact gates run and whether they passed.
- Whether local SaaS is running and the URL if restarted.
- Any gates intentionally skipped or blocked.

If any required gate was skipped, say "not declared 上线完成" and name the missing gate.
