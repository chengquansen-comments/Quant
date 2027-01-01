# MS271E 三轮精简 · MS273 至 MS275

**推荐把 MS275E 用作下一轮精简研究母版。三轮合并了第三仓资金需求计算、压缩了跨日状态、专用化了趋势与保护信号。原倍率与等风险均严格保住 MS271E 和 MS254C 的双成本年化与回撤，有 HYPE 段也不落后。**

不要继续把不同口径的短中期强度替换成一个数值。MS275F 和 MS275U 的原倍率年化均下降。MS275E 与正式版相比，等风险年化仍低 10.70／9.24 个百分点，撤前三大贡献段后落后，保留原策略资格结论。

唯一正式版仍为 MS185EM。MS271E 为研究母版，四条常规独立路径以原件核对，其余执行环境对照既有验证过的 MS254C 路径。两者不重复计入独立收益证据。下行保护、原有卖出步速和第三仓主动回收继续保留。

### 三轮修改

- **MS273E 结构**。合并到一条三仓申请和审批链。第三仓的软性资金需求只更新有效窗口，实际目标仍核对持仓及在途。删除未启用的假设预留试算和只记账不改变结果的提交中转。
- **MS274E 状态**。将不会触发正调配的币间约束专用化，删除恒零的第二组调整量，复用上一次授权和持仓历史。主动和被动回收分别保留一个是否已启用的标志。风险滚动计算只读取所需区间。
- **MS275E 信号**。只求原趋势增强所需四列，剔除无用反弹等分支，方向符号共用，保持不同强度口径。进一步合并强度的 MS275F、MS275U 是经济对照。不能把 14 列变 4 列解释为整套策略只剩 4 个信号。

### 证据

- [中文报告](data/local/soxs_template/research/z8-ms273-275-compact_20270101/report.md) · [交互图表，下载后在浏览器打开](MS275-view.html) · [统一研究状态](data/local/soxs_template/research/z8-ms273-275-compact_20270101/state.json)
- [冻结协议](data/local/soxs_template/research/z8-ms273-275-compact_20270101/00-plan/protocol.json) · [覆盖统计](data/local/soxs_template/research/z8-ms273-275-compact_20270101/00-input/support.csv) · [开发段锁定](data/local/soxs_template/research/z8-ms273-275-compact_20270101/05-match/results.json) · [等风险配平](data/local/soxs_template/research/z8-ms273-275-compact_20270101/05-match/fit.csv)
- [第一轮](data/local/soxs_template/research/z8-ms273-275-compact_20270101/01-structure/screen.csv) · [第二轮](data/local/soxs_template/research/z8-ms273-275-compact_20270101/02-state/screen.csv) · [第三轮及删减对照](data/local/soxs_template/research/z8-ms273-275-compact_20270101/03-signals/screen.csv) · [原倍率常规逐值核查](data/local/soxs_template/research/z8-ms273-275-compact_20270101/00-parity/proof.csv)
- [对 MS271E 母版原件](data/local/soxs_template/research/z8-ms273-275-compact_20270101/13-effects/parent.csv) · [对 MS254C](data/local/soxs_template/research/z8-ms273-275-compact_20270101/13-effects/ledger.csv) · [资金需求和内部信号](data/local/soxs_template/research/z8-ms273-275-compact_20270101/13-effects/inner.csv) · [分钟记录](data/local/soxs_template/research/z8-ms273-275-compact_20270101/13-effects/minute.csv) · [减仓和回收](data/local/soxs_template/research/z8-ms273-275-compact_20270101/13-effects/preserved.csv)
- [全窗、主窗、无币及有币](data/local/soxs_template/research/z8-ms273-275-compact_20270101/07-metrics/metrics.csv) · [资产与子仓贡献](data/local/soxs_template/research/z8-ms273-275-compact_20270101/12-attribution/cash.csv) · [仓位和订单差异](data/local/soxs_template/research/z8-ms273-275-compact_20270101/13-effects/flow.csv) · [有 HYPE 四格](data/local/soxs_template/research/z8-ms273-275-compact_20270101/07-metrics/hype.csv)
- [延迟入口复核](data/local/soxs_template/research/z8-ms273-275-compact_20270101/06b-pressure/handoff.csv) · [修订前后常规一致性](data/local/soxs_template/research/z8-ms273-275-compact_20270101/06b-pressure/normal.csv) · [八场景最终汇总](data/local/soxs_template/research/z8-ms273-275-compact_20270101/06b-pressure/scenarios.csv) · [峰值](data/local/soxs_template/research/z8-ms273-275-compact_20270101/06b-pressure/union.csv) · [逐组路径对照](data/local/soxs_template/research/z8-ms273-275-compact_20270101/13-effects/alignment.csv)
- [不重叠窗口胜率](data/local/soxs_template/research/z8-ms273-275-compact_20270101/07-metrics/windows.csv) · [按年拆解](data/local/soxs_template/research/z8-ms273-275-compact_20270101/07-metrics/years.csv) · [收益集中](data/local/soxs_template/research/z8-ms273-275-compact_20270101/07-metrics/concentration.csv) · [参数扰动与撤回](data/local/soxs_template/research/z8-ms273-275-compact_20270101/08-checks/checks.csv) · [时间滚动选择](data/local/soxs_template/research/z8-ms273-275-compact_20270101/08-checks/walk.csv)
- [累计 PBO](data/local/soxs_template/research/z8-ms273-275-compact_20270101/09-family/pbo.csv) · [DSR](data/local/soxs_template/research/z8-ms273-275-compact_20270101/09-family/dsr.csv) · [严格保留线](data/local/soxs_template/research/z8-ms273-275-compact_20270101/10-audit/retention.csv) · [逐项审查](data/local/soxs_template/research/z8-ms273-275-compact_20270101/10-audit/gates.csv)
- [计算内核](tools/soxs_template/z8_muq_model.py) · [最终账本入口](tools/soxs_template/z8_muq_book_r1.py) · [原减仓步速](tools/soxs_template/z8_mup_compat.py) · [原第三仓回收](tools/soxs_template/z8_muk_model.py) · [旧版证据](https://github.com/chengquansen-comments/Quant/blob/c71f6bbf93ff92095247afc8ca551a4034a9107b/research/z8-ms270-20270101/README.md)
- [文件索引](files.md) · [哈希清单](manifest.json) · [只读验证](verify.py)

### 复跑

2021 年 5 月 3 日至 2026 年 12 月 10 日共 1,409 个共同收益期。前 109 期为代理过渡，主窗从 2021 年 10 月 6 日起，共 1,300 期。入篮前后 982 与 318 期，均为已见历史。75,000 U 固定执行规模，净指数按日复合，UTC 20 点和纽约收盘按原时钟。加密逐分钟模拟，半导体和第三仓按日结算并计入压力义务。无真实账户或委托。

首次回放在延迟情景把篮子倾斜也延迟了一个收盘。r1 恢复原交接日的执行顺序，参数和开发锁定不变。06-pressure 保留首轮核验依据，仅其 single 环境已被替代。最终使用 06b-pressure 的 single 与 06-pressure 的其他七种情景。修订后独立复跑常规原倍率，前后数组逐项比较。

保留目录结构，Python 3.10 以上运行 `python -B verify.py` 可独立核对交付数据和主要指标。逐笔重演还需项目指定 Python 环境、原冻结上游、行情和 Quant 全工作区，数值线程为一，所有会话共享最多六进程。以下命令包括首次延迟审计与修订后的证据链。已封存阶段只读。

```powershell
python -B -m tools.soxs_template.z8_muq_base
python -B -m tools.soxs_template.z8_muq_batch book
python -B -m tools.soxs_template.z8_muq_batch parity fit metrics tests cash
python -B -m tools.soxs_template.z8_muq_stress_batch scenarios
python -B -m tools.soxs_template.z8_muq_stress_batch handoff
python -B -m tools.soxs_template.z8_muq_finish family_r1 analysis_r1 audit_r1 report_r1
```
