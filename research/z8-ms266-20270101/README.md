# MS266–269 · 木生火与第二次加仓

**正式 MS185EM 保持不变。确认追加 MS267C 比只做首步 MS266P 的主窗净年化多 0.128／0.015 个百分点，日历最大回撤加深 0.032／0.043 个百分点，两档共同 Calmar 都下降。相对机械追加 MS267M，终值低 0.046%／0.114%。未证实第二次加仓具有独立价值。**

正式 MS185EM 是唯一母版。MS254C 为独立对照。有 HYPE 段各项净终值及共同收盘 Calmar 均高于正式版，但日历回撤多出不足 0.00000004 个百分点，按原始精度全部未过严格门槛。即使按显示精度视为相同，全期 Calmar 和收益集中度仍未过关。未更改正式策略、检阅或委托。

### 研究报告和决策依据

- [完整中文报告](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/report.md) · [交互曲线，下载后在浏览器中打开](MS269-view.html) · [研究状态](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/state.json)
- [冻结策略与判据](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/00-plan/protocol.json) · [信号覆盖](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/00-input/support.csv) · [关闭机制核对](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/00-parity/proof.csv) · [开发期锁定](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/05-match/results.json)
- [MS266P 首步](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/01-probe/screen.csv) · [MS267M 与 MS267C](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/02-confirm/screen.csv) · [MS268F 延续](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/03-carry/screen.csv) · [MS269L 精简](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/04-lean/screen.csv)
- [原倍率及等风险分段表](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/07-metrics/metrics.csv) · [倍率校准](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/05-match/fit.csv) · [有 HYPE 门槛](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/07-metrics/hype.csv) · [峰谷的目标与库存差](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/13-merged/trough.csv)
- [固定时点区分修复是否延续](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/10-audit/detection.csv) · [28 段修复](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/13-merged/episodes.csv) · [首步与二档申请](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/13-merged/actions.csv) · [完整组合配对差](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/13-merged/pairs.csv)
- [真正新增与旧仓覆盖](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/15-execution/summary.csv) · [逐腿核算](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/15-execution/legs.csv) · [各腿净现金](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/12-attribution/cash.csv) · [单次撤回和执行拆分](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/15-execution/episodes.csv) · [分段撤回](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/14-withdraw/checks.csv)
- [原规则未覆盖后的首步延续诊断](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/11b-bridge/bridge.csv) · [中断记录](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/11-bridge/failed_run.json) · [重复路径核对](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/10-audit/duplication.csv)
- [八个执行情景](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/06-pressure/scenarios.csv) · [第二档的同环境差额](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/10-audit/direct.csv) · [压力峰值](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/06-pressure/union.csv) · [窗口胜率](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/07-metrics/windows.csv) · [事件集中度](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/07-metrics/concentration.csv)
- [扰动与切回正式](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/08-checks/checks.csv) · [滚动选择](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/08-checks/walk.csv) · [家族 PBO](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/09-family/pbo.csv) · [DSR](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/09-family/dsr.csv) · [完整门槛](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/10-audit/gates.csv) · [最终结论](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/10-audit/verdict.csv)
- [信号与成交确认算法](tools/soxs_template/z8_muo_model.py) · [订单和资金重放](tools/soxs_template/z8_muo_book.py) · [逐段撤回](tools/soxs_template/z8_muo_withdraw.py) · [复核脚本](verify.py) · [文件索引](files.md) · [哈希清单](manifest.json) · [上轮空间估计](https://github.com/chengquansen-comments/Quant/blob/fc823dd97524d8592f1a069307e9e094f3c0b32c/research/z8-ms261-20270101/README.md)

### 换仓阻塞的独立风险

[事后核对前三个差异日](data/local/soxs_template/research/z8-ms266-269-woodfire_20270101/16-stuck/events.csv)。在换仓阻塞主成本模拟中，2022 年 4 月 8 日至 11 日，正式版、MS266P 与 MS267C 都已要求退出 SOL。正式版期末接近零，MS266P 和 MS267C 仍分别占固定账户名义约 33.88% 与 33.89%。两方案的加密仓单期均比正式版多亏约 2,372 U。这是事后挑选的压力情景，不是常规回放、真实成交或事前判断。单做首步也暴露同类问题，应将存量未退风险与第二档的净作用分开评估。

### 解释边界

单独撤回 2023 年 1 月 6 日开始的修复，主压两档终值仍比 MS266P 高 0.0643%／0.0085%。撤回 2022 年 3 月 17 日开始的修复，压力成本则落后 0.0250%。切回整个 2021 年 10 月 6 日至 2022 年 10 月 25 日区间是另一项检验。每一次撤回都从原路径连续计算，多个影响不能简单相加。

起于 2021 年 5 月 3 日，止于 2026 年 12 月 10 日。初始 109 期为代理，去代理主窗 1,300 期，前 813 期锁定，后 487 期只检验。2025 年 9 月 5 日入篮前 982 期、入篮后 318 期，均属已见历史。固定 75,000 U 执行，净收益指数按日复合。日线决策。分钟只用于估价、模拟成交和压力，半导体及第三仓按日结算。第二档确认净增为保守数量归因，半导体用日结目标持仓代理。仅用于研究。

### 复跑

保留本目录结构并运行 `python -B verify.py` 可用 Python 3.10 以上离线复核主要证据。逐笔重算需要 Quant 工作区原始冻结路径、行情及指定 Python 环境，使用 NumPy 1.26 与 psutil，受本机多对话共享进程上限约束。本包不包含原始分钟行情或真实账户数据。

```powershell
python -B -m tools.soxs_template.z8_muo_base
python -B -m tools.soxs_template.z8_muo_batch book parity
python -B -m tools.soxs_template.z8_muo_batch fit metrics tests cash
python -B -m tools.soxs_template.z8_muo_batch analysis bridge_r1 withdraw pressure
python -B -m tools.soxs_template.z8_muo_finish execution stuck family_final audit report
```

11-bridge 的两项指标曾重名，11b-bridge 区分列名并核验原数组一致。复跑需保留 11-bridge 的四个中断前归档文件供比对。家族统计以 family_final 入口为准，包含事后诊断，不把同一经济路径重复当作独立证据。
