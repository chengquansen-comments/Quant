# MS254C 三轮精简

**若要求保留 MS254C 的原有卖出步速，优先 MS271E 紧凑实现。MS271L 常规双成本逐值相同，但遇到大额连续减仓有意改变了行为。若允许实际删一项交易判断，开发期锁定的 MS272C 达到精简保留线，原倍率主窗年化高 0.356／0.242 个百分点，日历回撤加深 0.080／0.076 个百分点。**

MS254C 为研究母版，MS185EM 是唯一正式策略。组合收益、审计与晋升结论分开。没有修改策略登记、实仓、检阅和委托。

### 版本差异和建议

- 第一轮 MS270E 合并重复的风险释放与五期抵扣计算，删去不影响 MS254C 仓位的卖出盈亏与来源标签。
- 第二轮 MS271L 去掉加密保护层的无效等待窗口、主动恢复分支和上期主动卖出向量，每期额外主动卖出固定封顶 2.5 点。另补做 MS271E 兼容实现，保留原步速。前者在连续放量减仓时可能改变行为。
- 第三轮 MS272C 只保留本期短、中效率的主动减仓确认。MS272W 只停加第三仓，不主动收回。MS272J 同时使用两项删减。三条路径均从 MS271L 出发。
- 建议保留第三仓主动回收，不采用 MS272W 或 MS272J。MS272C 额外主动卖出从 22／23 期减到 9／9 期，微小收益主要来自 ETH，回撤和较低 Calmar 均逊于 MS254C。保留精简研究对照，不据此改变正式 MS185EM。

### 风险复核

MS270E 和 MS271L 各有 32 组历史路径逐值一致。MS271E 另做四条完整常规回放和八情景逐次算法核对。MS272C 在主成本原倍率下多出 2025-05-08 一个压力预警日期。样本与原母版共同存在延迟一期峰值超过 100% 的风险，仍低于 200% 研究线。累计 1,620 条配置的主窗八分块 PBO 为 32.86%，不能晋升。

### 报告与证据

- [完整中文报告](data/local/soxs_template/research/z8-ms270-272-lean_20270101/report.md) · [交互比较，下载后在浏览器打开](MS272-view.html) · [研究状态](data/local/soxs_template/research/z8-ms270-272-lean_20270101/state.json)
- [冻结协议与判据](data/local/soxs_template/research/z8-ms270-272-lean_20270101/00-plan/protocol.json) · [原信号支持度](data/local/soxs_template/research/z8-ms270-272-lean_20270101/00-input/support.csv) · [开发期锁定](data/local/soxs_template/research/z8-ms270-272-lean_20270101/05-match/results.json)
- [MS270E](data/local/soxs_template/research/z8-ms270-272-lean_20270101/01-credit/screen.csv) · [MS271L](data/local/soxs_template/research/z8-ms270-272-lean_20270101/02-guard/screen.csv) · [MS272C、W、J](data/local/soxs_template/research/z8-ms270-272-lean_20270101/03-collapse/screen.csv) · [兼容实现 MS271E](data/local/soxs_template/research/z8-ms270-272-lean_20270101/04-compatible/proof.csv)
- [常规路径逐字段核对](data/local/soxs_template/research/z8-ms270-272-lean_20270101/00-parity/proof.csv) · [连续减仓的差异边界](data/local/soxs_template/research/z8-ms270-272-lean_20270101/00-parity/boundary.csv) · [八环境路径差异](data/local/soxs_template/research/z8-ms270-272-lean_20270101/13-effects/alignment.csv) · [兼容实现逐次核对](data/local/soxs_template/research/z8-ms270-272-lean_20270101/13-effects/identity.csv)
- [原倍率与等风险指标](data/local/soxs_template/research/z8-ms270-272-lean_20270101/07-metrics/metrics.csv) · [仅调加密的开发期配平](data/local/soxs_template/research/z8-ms270-272-lean_20270101/05-match/fit.csv) · [对研究母版的保留率](data/local/soxs_template/research/z8-ms270-272-lean_20270101/13-effects/pairs.csv) · [分段和订单变化](data/local/soxs_template/research/z8-ms270-272-lean_20270101/13-effects/flow.csv) · [各腿现金归因](data/local/soxs_template/research/z8-ms270-272-lean_20270101/12-attribution/cash.csv)
- [有 HYPE 四格要求](data/local/soxs_template/research/z8-ms270-272-lean_20270101/07-metrics/hype.csv) · [执行压力](data/local/soxs_template/research/z8-ms270-272-lean_20270101/06-pressure/scenarios.csv) · [压力峰值](data/local/soxs_template/research/z8-ms270-272-lean_20270101/06-pressure/union.csv)
- [窗口胜率](data/local/soxs_template/research/z8-ms270-272-lean_20270101/07-metrics/windows.csv) · [集中度](data/local/soxs_template/research/z8-ms270-272-lean_20270101/07-metrics/concentration.csv) · [参数扰动、按时间重选与切回正式](data/local/soxs_template/research/z8-ms270-272-lean_20270101/08-checks/checks.csv) · [切回上一轮](data/local/soxs_template/research/z8-ms270-272-lean_20270101/14-parent/checks.csv)
- [累计家族 PBO](data/local/soxs_template/research/z8-ms270-272-lean_20270101/09-family/pbo.csv) · [DSR](data/local/soxs_template/research/z8-ms270-272-lean_20270101/09-family/dsr.csv) · [精简与晋升分别判定](data/local/soxs_template/research/z8-ms270-272-lean_20270101/10-audit/retention.csv) · [逐项结果](data/local/soxs_template/research/z8-ms270-272-lean_20270101/10-audit/gates.csv)
- [精简计算](tools/soxs_template/z8_mup_model.py) · [保留原步速的计算](tools/soxs_template/z8_mup_compat.py) · [组合回放](tools/soxs_template/z8_mup_book.py) · [八情景核对](tools/soxs_template/z8_mup_scenarios.py)
- [复核脚本](verify.py) · [文件索引](files.md) · [哈希清单](manifest.json) · [MS254C 原研究](https://github.com/chengquansen-comments/Quant/blob/7f43d7efd50b8215ebc4ace2355a60ca46a02a3f/research/z8-ms253-20270101/README.md)

### 观察范围

历史从 2021 年 5 月 3 日开始，到 2026 年 12 月 10 日。前 109 期代理过渡，主窗 1,300 期，前 813 期开发锁定。HYPE 入篮前 982 期，后 318 期。固定执行规模 75,000 U，组合净收益指数复合，收益为历史模拟。分钟只用于执行和风险核验。半导体与第三仓按日结算，盘中计义务。

剔除没有参与计算的记录不会自动改变成交。本次结构核算只针对实际动过的模块，调试字段与独立经济信号分列。MS271E 为补充的等价算法核查，没有另行选参、排序或计独立支持。

### 复核和复跑

完整下载此目录，Python 3.10 以上执行 `python -B verify.py`，无需回放行情即可验签，核对主要指标、额度、成交、仓位、压力、撤回、风险匹配与四格要求。完整重演需 Quant 原工作区、同一上游归档及原始行情，不附真实账户或原始分钟数据。使用项目的 Python 环境和 NumPy 1.26、psutil，数值线程设为 1，共享全机六进程上限。已封存阶段会检查哈希后跳过。

```powershell
python -B -m tools.soxs_template.z8_mup_base
python -B -m tools.soxs_template.z8_mup_batch book
python -B -m tools.soxs_template.z8_mup_batch parity fit metrics
python -B -m tools.soxs_template.z8_mup_batch tests cash
python -B -m tools.soxs_template.z8_mup_batch compat_check withdraw scenarios
python -B -m tools.soxs_template.z8_mup_finish analysis family audit report
```
