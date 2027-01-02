# MS275E 原生组合复核与回测

本次接入的正式策略为 `Z8.MS275E@0.1.0`，复验版本为 `ms275e-native@1.0.0`。保留原倍率、账户前态与费用。新增 SaaS 只读计算进程，只接受本机标准输入。没有 HTTP 监听、Agent 连接、数据库写入或交易凭据。禁止把单资产 K 线交给组合入口。

## 在完整 Quant 工作区构建

```powershell
$env:PYTHONPATH=Join-Path $env:USERPROFILE 'AppData/Local/QuantSaaS/research/numpy126-jlv'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$env:PYTHONIOENCODING='utf-8'
$env:GOMAXPROCS='1'
go build -p 1 -o bin/saas-ms275e.exe ./cmd/saas-ms275e
go test -p 1 ./internal/strategies/ms275e ./internal/adapters/backtest ./internal/saas/strategyregistry ./internal/saas/ms275ereview
```

## 独立只读核验

```powershell
python -B -m tools.soxs_template.z8_official_review verify
python -B -m tools.soxs_template.z8_ms275e_native_review
```

按现有 [MS275E 接管手册](ms275e-handoff.md) 使用本版相邻收据。首次接管已经完成。上述命令不采集实仓，不向研究目录导出任何账户数据。历史收据由原算法逐字节复核后，原生复核各数值允许绝对误差 1e-10。接管分支追加新收据时，按原生计算结果保存，写入 `decision_engine=ms275e-native@1.0.0`，同时要求原算法对照通过。旧账不回填。

## 历史复查

需要完整本地冻结上游和既有研究依赖。按根约束分时执行，保留断言。在新的无输出复现环境运行下面的命令。原有 04 证据不覆盖。复查已保存的路径可单独执行最后一条。

```powershell
python -B -m tools.soxs_template.z8_ms275e_native_replay 04 reference main
python -B -m tools.soxs_template.z8_ms275e_native_replay 04 native main
python -B -m tools.soxs_template.z8_ms275e_native_replay 04 reference stress
python -B -m tools.soxs_template.z8_ms275e_native_replay 04 native stress
python -B -m tools.soxs_template.z8_ms275e_native_diff
```

原生进程通过 `strategyregistry.RunBacktest` 或 `strategyregistry.RunStep` 调用同一 `ms275e.Step`。阶段依次为篮子、第三仓主动回收、被动预留释放、增强审批、存量保护。每次都将原生输出回送对应的共享交易适配器，继续生成下一阶段的输入。主、压和前缀的状态相互隔离。输入来自原有冻结框架的子策略、成分准入、配额、基础审批和市场可见数据。不得将待核版当日最终目标、成交或组合净值回填为信号。

历史加密按原报价和数量，原生计算严格穿越时的逐分钟参与量和整手成交。持仓按实际成交时点延续并扣资金费和手续费。半导体使用原三腿日级损益、实际订阅倍率和各腿资金占用，第三仓使用共享成交适配后的数量、价格和费用。三仓总账及含休市的复合曲线由 Go 重算。代理期保留历史规则及交接，不赋予缺失的分钟成交资料。历史对账是相同上游下的实现等价性检查，不能代替真实交易所成交检验。
