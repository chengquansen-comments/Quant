# P07 研究索引

[结论与异常案例](README.md) · [完整冻结协议](study/protocol.json) · [文件校验摘要](manifest.json)

## 数据和复算边界

- [原档摘要与缺口修补](inputs/evidence.json) · [开发期事件支持](inputs/support.csv) · [候选事件清单](study/events.csv.gz) · [相对价格与资金路径](inputs/events.json.gz)。
- [主假设门槛](study/gates.csv) · [所有配置与失败状态](study/results.csv) · [主设置逐笔诊断](study/primary.jsonl.gz) · [复验期事件明细](study/events_review.csv)。
- [去掉最佳样本与单币](study/withdrawals.csv) · [保证金敏感性](study/margin.csv) · [价差分解](study/dislocation.csv)。
- [方案](../../../tools/return_distribution/p07/plan.json) · [来源检查](../../../tools/return_distribution/p07/prepare.py) · [标记价补洞](../../../tools/return_distribution/p07/repair.py) · [分钟特征](../../../tools/return_distribution/p07/events.py)。
- [独立 SaaS 决策与回放](../../../internal/saas/p07lab/step.go) · [边界测试](../../../internal/saas/p07lab/step_test.go) · [回放入口](../../../tools/return_distribution/p07/cmd/main.go) · [分组与评分](../../../tools/return_distribution/p07/run.py) · [交易复算](../../../tools/return_distribution/p07/audit.py) · [价差诊断](../../../tools/return_distribution/p07/dislocation.py)。

每个币种有 2,674,080 个预期分钟，含 2020 年 12 月预热。2021–2025 年先验收币安分钟归档校验文件，补充以日档和公开标记价接口为准。BTC、ETH 各有 5,571 条资金结算，SOL 5,646 条，含预热。资金费按事件时刻向存量仓位先计后交易。缺结算标记价时分别有 3,193、3,193、3,268 条用小时开盘标记替代。研究期成交分钟没有缺行，修补后仍有 ETH 11 个、SOL 8 个标记分钟缺失。信号线缺标记价剔除，持仓遇无法核验的标记价则整条配置在对应窗口失效。未调用交易账户。

55,199 条为振幅、成交额均超过或等于 3 倍的候选记录，包含邻档与同一时刻多个币。时间字段 day 为 UTC 五分钟结束时刻。bars 从该时刻起按分钟保存 40 行。成交开盘、标记开高低及多头每单位资金支出均除以信号成交收盘价。无量或缺价用零作不可用标记，不能按零价成交。这个衍生面板可以独立复算事件后的策略试验，不含整个交易所历史盘口。重建原始候选还需要原工作区冻结行情与数据中心桥接。没有使用 2026 年行情作训练或验收。

## 试验族

策略族为 P07-minute-anomaly@0.1.0。各版本以 family、arm、side、K、H、S、Tier 组成，实际编号列于协议及结果表。K 为五分钟对数振幅和成交额分别相对前 288 根完整五分钟中位数的最低倍数。上影方向和下影方向比较相对前收的最大对数偏移，取较大的方向。finish 为沿该方向从反端到收盘的对数区间比例。

- extended 表示 finish ≥ 0.8，rejected 表示 finish ≤ 0.3。tail 是 extended 中对数振幅 ≥ 2% 的子集。sync 要求另一个币种同向达到 K 倍振幅及成交额，solo 为其余 extended。basis 要求成交收盘与标记收盘对数差绝对值 ≥ 0.001，方向取差值符号。
- follow 顺着上述方向，fade 反向，各自拆为做多与做空。每个规则独立账户，同刻取两项相对倍数较小者最大的币，再按 BTC、ETH、SOL 顺序破同分。每次占用一个固定 60 分钟研究窗口，不重叠。信号发生在窗口首端，每年末预留 45 分钟，避免跨年计分。
- 主设置 K4、H15、S100、L10。H 为成交后持仓上限分钟，S 为止损基点。K 邻档 3 和 5，H 邻档 5 和 30，S 邻档 60 和 140。L10 使用 10 倍和 10% 保证金，L20 使用 20 倍和 5%，L20H 使用 20 倍和 20%，L5H 使用 5 倍和 80%。除主设置逐维变化，L20H 另做时长和止损邻域，共 14 组 × 24 个主假设 × 4 套执行场景。
- 每个账户初始 100,000 USDT，逐笔复利，不累加多条配置。单边手续费 5 bp，主滑点 5 bp、压力滑点 25 bp。主、压力均在信号后等一整分钟才取下一分钟开盘。标记不利极值碰止损后，取该触发分钟之后的开盘。晚到场景两者改为偏移三分钟，计划到期退出优先。部分成交场景入场半量，出场拆两次。触发以后仍要持续承受至成交前的压力。计划退出只使用已知持有时间，缺交易最多顺延两分钟。未按目标止损价保证成交，未模拟真实逐笔排序、排队或订单深度。
- 隔离代理以分配保证金加浮动盈亏，减去资金费、手续费和 3% 标记名义检查。触线或抵押额耗尽时不推定实际清算损失，不输出整窗收益。逐笔诊断保留该时刻之后的独立事件，不能拼成已强平后继续交易的净值。压力回撤是每笔前的历史已结算高点相对该笔最差权益，未计未实现盘中盈利峰值。
- 开发期 2021–2023，复验期 2024–2025，均为已有历史。先看各方向事件支持及阈值两侧，筛选与复验分开。主成本和压力成本均要求正复利、至少 30 笔、两年盈利且去掉最好月仍为正。复验还要通过延迟、部分成交、相邻门槛及杠杆压力检查。按三个月循环块、30,000 次重采样，对 24 个方向假设分别与现金、同事件反向对照比较，单侧下界按 0.05/48 校正。没有开发通过项。后段只作预先限定的失败诊断，不能据复验收益反选阈值。

## 运行核验

Go 全量检查覆盖 215 个包。另用 Python 独立核对了主设置四场景共 104,971 次可结算观察的成交、费用、资金费和净损益，以及 48 对同事件反向样本。不同规则与重复情景不是独立交易机会。主要回放使用 Python 3.11、NumPy 2.4.6、Go 1.26.4，原始行情汇总另用 pandas。以下命令在固定提交的仓库根目录执行，回放写入新目录。

```sh
go test ./internal/saas/p07lab ./tools/return_distribution/p07/cmd
python -B -m tools.return_distribution.p07.run --src reports/research/p07-anomalies/inputs --out data/local/replay-p07
python -B -m tools.return_distribution.p07.audit reports/research/p07-anomalies/inputs data/local/replay-p07
python -B -m tools.return_distribution.p07.dislocation --src reports/research/p07-anomalies/inputs --out data/local/replay-p07
```
