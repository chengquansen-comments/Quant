# BTC 加密仓风险研究

**2026-12-11**。本轮继续原 BTC 周期与修复项目，在截止 2026-12-09 的已见历史上复算样本支持，并对原 30 日下行风险模型做同原点转移诊断。两个实验分别在运行前冻结并编号。证据级别为 E2，真正前瞻样本为 0。

## 样本支持 `crypto-sleeve-sample-support@1.0.0`

按原 A/C 共同因子口径、减半验证折、训练隔离和标签成熟规则计数。原点间隔最少为期限加一天。去掉样本数最多的折后，在剩余原点重新计算。分离标签可能来自同一经济事件；完整折数量只表示可估计性。复算与原研究冻结的 27 组比较逐折计数一致。 [冻结协议](sample-support-v1/protocol.json) · [结果和逐折、逐阈值证据](sample-support-v1/results.json) · [汇总 CSV](sample-support-v1/evidence.csv)

| 研究范围 | 期限 | 可评分原点 | 分离标签 | 合格完整折 | 去除最大折后分离标签 |
| --- | ---: | ---: | ---: | ---: | ---: |
| A 收益，BTC-REF | 7 日 | 3,782 | 474 | 2 | 295 |
| A 收益，BTC-REF | 30 日 | 3,713 | 122 | 2 | 76 |
| A 收益，BTC-REF | 90 日 | 3,533 | 40 | 2 | 25 |
| A 收益，BTC-REF | 180 日 | 3,263 | 19 | 2 | 12 |
| A 收益，BTC-REF | 365 日 | 2,708 | 8 | 2 | 5 |
| A 收益，BTC-REF | 730 日 | 942 | 2 | 0 | 1 |
| C 下行风险，Binance BTCUSDT | 7 日 | 2,388 | 299 | 1 | 120 |
| C 下行风险，Binance BTCUSDT | 30 日 | 2,342 | 77 | 1 | 31 |
| C 下行风险，Binance BTCUSDT | 90 日 | 2,222 | 25 | 1 | 10 |
| C 下行风险，BTC-REF 覆盖对照 | 30 日 | 3,713 | 122 | 2 | 76 |

- **180 日收益样本勉强可估计。** 移除最大折后只剩 12 个分离标签，等于原样本门槛，且失去一个完整折。旧冻结比较中 R2 相对回撤改善 8.23%，相对 SMA365 恶化 6.27%，两组均未通过。较短的 90 日样本更充足，旧 R2 对两基线的误差仍分别恶化 32.70% 和 41.70%。365 日按 M2b 裁决继续关闭。 [原研究](https://github.com/chengquansen-comments/Quant/blob/2a195c634d5675f2c3118ef23464d6354fe0f03c/docs/research/crypto-cycle-risk-recovery-v3.0/README.md) · [M2b 独立裁决](https://github.com/chengquansen-comments/Quant/blob/f07320eb63a82b58801ead403ca13411ee0e2157/research_hub/inbox/crypto-v3-m2b-preregistration.review.v1.json)
- **30 日现货风险的深跌样本集中。** 2016 年起始折有 427 个成熟测试原点，但符合共同因子条件的训练原点为零，因此没有评分。原 60% 回撤线深侧有 350 个可评分原点、14 个分离标签，其中最大连续深跌段占深侧 79.4% 的原点。删段后剩 5 个分离标签。20%、40%、60% 的双侧数据全部保留，该集中度按观察数计算。 [逐折及双侧明细](sample-support-v1/results.json)

## 30 日风险转移复核 `crypto-sleeve-risk-lens-transfer@1.0.0`

比较在各自波动率、下行波动率和 EWMA 基线上加入同一原冻结趋势项。两档案匹配版使用完全相同的训练和测试原点，分别用各自收盘路径的最大不利波动标签训练。沿用原方程、训练期标准化、隔离和标签规则。相对改善为 `1 − 候选 MSE / 基线 MSE`，负值表示误差上升。 [冻结协议](risk-lens-transfer-v1/protocol.json) · [结果与区块、折剔除](risk-lens-transfer-v1/results.json) · [逐折 CSV](risk-lens-transfer-v1/evidence.csv)

| 归档 | 分离标签 | 波动率 | 下行波动率 | EWMA |
| --- | ---: | ---: | ---: | ---: |
| Binance BTCUSDT，同原点 | 77 | −2.98% | −1.35% | −2.09% |
| BTC-REF，同原点 | 77 | −6.26% | −2.28% | −5.50% |
| BTC-REF，最长可用 | 122 | −0.20% | −0.35% | −0.32% |

同原点的两个档案各有两个评分折，三个基线共 12 个逐折比较全部为负；分别剔除最大绝对损失贡献的 30 日区块或整折后，六个同原点结果仍为负。参考价最长窗覆盖三个评分折，仅 2020 年起始折的三个结果为正，幅度均低于 5% 的原经济门槛。最长窗三组 95% 区块复抽区间均跨零，同原点的区间见结果。区间用于已见历史诊断，且两行情源描述同一个 BTC 市场。 [配对结果](risk-lens-transfer-v1/results.json)

**研究结论。** 延长参考价历史消除了 30 日风险窗口的完整折数量短缺，测得的趋势增量仍不足。短化周期可改善样本支撑，现有结果未支持沿用原价格趋势项做风险分档。后续若重新预注册修复信号，应优先补齐可核验的首次可见与实际接收时间，并继续用三个波动率对照和深跌分层做验证。当前结果保持 BTC 档案研究等级。Z2 的原生 UTC 20:00 决策与下一根可执行日线需要单独验证。

## 复算

在隔离工作树保留前轮固定源码和可读 Git 对象。样本审计只需 Python 标准库；风险诊断另使用 NumPy。分别签出下列代码提交，再从仓库根运行，输出目标需为空路径。

- 样本支持代码 [`9b8b150d`](https://github.com/chengquansen-comments/Quant/commit/9b8b150d617e48353ca11ec99f5d0089b5cd15eb)。运行 `python -B research_hub/projects/crypto-cycle-surface/research/sample-support-v1/audit.py <output> --code 9b8b150d617e48353ca11ec99f5d0089b5cd15eb`。
- 风险转移代码 [`2838c721`](https://github.com/chengquansen-comments/Quant/commit/2838c7212d69b6c01bec8f67fdd86f728d14de85)。PowerShell 先执行 `$env:PYTHONPATH=(Get-Location).Path`，再运行 `python -B research_hub/projects/crypto-cycle-surface/research/risk-lens-transfer-v1/audit.py <output> --code 2838c7212d69b6c01bec8f67fdd86f728d14de85`。

`go list ./...` 和 `go test ./...` 均通过。两次运行直接使用冻结 Git 源对象，并记录 SHA-256。交付包含衍生汇总和复算代码。
