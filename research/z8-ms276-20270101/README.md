# MS276–279 · 三仓上游的重复调整

**保留 MS275E 作为研究母版，MS276D 作为原倍率收益观察。六个方案对正式 MS185EM 均通过有 HYPE 四格检验，但对 MS275E 的原倍率入篮后终值均有退步。MS276D 原倍率主窗年化和最大回撤均有改善，按相同风险匹配后终值却少 1.02%／0.27%。**

不采用 MS279L 替代联合版。MS277R 可作为低回撤对照。下一步若继续，优先检验重复折扣是否集中在错误减仓或持仓滞后，并保留不干预对照。当前结果不足以改变正式版。

### 结论与范围

本轮以修订交接的 MS275E 为研究母版，正式 MS185EM 保持不变。前期锁定的优化代表为 MS276D，简化对照为 MS279L。没有修改登记、日常仓位检阅、真实账户或委托。所有候选与两条基线各走独立账本，正式登记与母版对照不复用候选的中间持仓。

- [完整研究报告](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/report.md) · [交互图表，下载后在浏览器打开](MS279-view.html) · [研究状态](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/state.json)
- [预先冻结的版本和判据](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/00-plan/protocol.json) · [信号覆盖](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/00-input/support.csv) · [关闭干预核对](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/00-parity/proof.csv) · [开发期锁定](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/05-match/results.json)
- [第一轮抵扣同向减仓](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/01-down/screen.csv) · [第二轮限制重复放大](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/02-up/screen.csv) · [第三轮资金回收与联合](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/03-funding/screen.csv) · [篮子净额精简](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/04-lean/screen.csv)
- [净值指标及分段](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/07-metrics/metrics.csv) · [有 HYPE 四格要求](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/07-metrics/hype.csv) · [配平系数](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/05-match/fit.csv) · [固定母版倍率和各自配平的贡献](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/17-scale/decomposition.csv)
- [三仓净现金及各币损益](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/12-attribution/cash.csv) · [额度与预留](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/13-effects/usage.csv) · [交互增益拆分](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/13-effects/interaction.csv) · [各版本配对](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/13-effects/pairs.csv)
- [事后市场阶段归因](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/15-cycle/regimes.csv) · [贡献最大的日期](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/15-cycle/extremes.csv) · [15% 与 20% 日历回撤逐次明细](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/16-drawdowns/events.csv)
- [执行与压力八情景](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/06-pressure/scenarios.csv) · [对同情景母版](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/13-effects/alignment.csv) · [压力峰值](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/06-pressure/union.csv)
- [撤回至母版](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/14-mother/checks.csv) · [撤回至正式、滚动选择与步长敏感性](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/08-checks/checks.csv) · [分窗胜率](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/07-metrics/windows.csv) · [集中度](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/07-metrics/concentration.csv)
- [累计家族 PBO](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/09-family/pbo.csv) · [DSR](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/09-family/dsr.csv) · [逐项审查](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/10-audit/gates.csv) · [相对两个基线的结论](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/10-audit/retention.csv)
- [计算内核](tools/soxs_template/z8_mur_model.py) · [三仓回放](tools/soxs_template/z8_mur_book.py) · [上轮原始研究](https://github.com/chengquansen-comments/Quant/blob/dffd2d980e821deadf35cf489b549f8fbc2f7d0f/research/z8-ms273-20270101/README.md) · [离线复核](verify.py) · [全部文件](files.md) · [哈希清单](manifest.json)

### 换仓阻塞反证

原倍率下，MS276D 对同样阻塞的母版终值低 4.05%／3.71%。2023 年 6 月 9 日至 12 日的主成本路径中，MS276D 与母版的 SOL 目标均约为账户的 4% 至 5%，两者期末库存名义却分别约 15.7% 和 4.7%。这是按结果选出的压力案例，不能用于择时。详见[逐期对照](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/18-blockage/events.csv)和[静态剔除](data/local/soxs_template/research/z8-ms276-279-upstream_20270101/18-blockage/summary.csv)。

### 复现口径

2021 年 5 月 3 日至 2026 年 12 月 10 日共 1,409 期，前 109 期代理单列，主窗 1,300 期。原倍率 1.075，75,000 U 固定执行，组合净值指数逐日复合。以所有共同收盘为计算基础，日历回撤含周末。决策按原时钟，分钟仅用于计价、成交和压力。半导体与第三仓按日计价、盘中计未平义务。全部为已见历史，不能视为实际投资回报。

下载此目录后用 Python 3.10 或以上运行 `python -B verify.py` 核对清单、手数与压力限制、三项新增调整、净值指标、分段、切回、倍率归因及回撤事件。完整交易重放需要原 Quant 工作区、同版冻结数据和行情，使用项目 Python 环境及 NumPy 1.26、psutil。原始分钟行情与真实账户资料未分发。

本次遵照先前指定的完整账本方式。数值库单线程，研究进程在本机所有对话之间共享最多六个名额。项目内按以下顺序复跑，已完成阶段做哈希核对后跳过。使用 scenarios 入口，延迟一期的对照读自上轮 06b-pressure。其余环境读取原始七条路径。日期沿用研究开始日。

```powershell
python -B -m tools.soxs_template.z8_mur_base
python -B -m tools.soxs_template.z8_mur_batch book parity fit metrics tests cash
python -B -m tools.soxs_template.z8_mur_batch cycle drawdown scale withdraw scenarios
python -B -m tools.soxs_template.z8_mur_finish family blockage analysis audit report
```
