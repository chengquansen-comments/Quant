# AI 版美林时钟 2.0 经济机制与资产映射验证

**本轮保留 D、S 作为局部经济假说。全产业时钟、可重复的资产映射和增量领先关系均未验证。** 沿用 `ai-clock-validation@0.1.0`，行情与评价用数据截至 2026-11-30。上一轮为 `6f22f75e3863` 的分层风险平价研究。 [上一轮固定证据](https://github.com/chengquansen-comments/Quant/tree/6f22f75e3863081fb1e4dd36a071cfc7178b9042/docs/research/ai-all-weather/2026-12-10)

| 阶段 | 验收结果 | 可核对的证据 |
| --- | --- | --- |
| P0 经济学对应 | 局部含义成立，统一稀缺轴出现反例 | AWS 同款 P5 报价下调 44%，同期 CBRE 机房空置率由 1.9% 降至 1.6%。[机制、因果图与可证伪条件](economics.md) |
| P1 资产池 | 30 只真实 ETF，历史覆盖随上市变化 | 指数沿革、流动性、条件行情覆盖、最新快照持仓和重叠。[ETF 与指数审计](assets/README.md) |
| P2 环境识别 | A 类 0 个，B 类局部应用与基建各 1 个，混合 2 个 | 公开日期、口径断点和未知状态均保留在 [识别账本](evidence/economic-labelling-ledger.csv) 与 [事件账本](evidence/event-ledger.csv)。 |
| P3–P4 收益映射 | 24 项总体映射均为证据不足，观察到 3 个局部反例 | 生产相对应用在两个局部样本中同向。治理在局部基建样本的 Beta 调整收益为 −11.56%。[收益差异矩阵](evidence/mapping-difference.csv) · [配对和压力验证](validation.md) |
| P5 领先滞后 | ETF 价格 0/48，产业观察 0/15 | 价格领先的最小原始 p 值约 0.0503，Holm 调整后为 1.000。产业样本未达到历史与滚动验证要求。[领先与预测证据](evidence/lead-lag.csv) |
| P6 双时钟 | 16 格中 A 类可估交互 0 格 | 两个有方向的局部 B 事件都落在初值宏观过热读数中，独立解释力不可识别。[联合环境矩阵](evidence/joint-4x4.csv) |
| P7–P8 组合阶段 | 前序证据不足，候选构建未启动 | 强基线原成绩及静态结构的下一步证据条件见 [资产映射与组合建议](mapping.md)。 |

## 资产收益热力图

左图按真实 ETF 的 63 日含分配收益，右图扣除在事件前估计的 SPY 与 QQQ–SPY 暴露。B 类列只对应公开经济事件的局部窗口。C 类与宏观压力窗口可在单独证据表中读取。

![30 只 ETF 在四个 B 类局部事件中的原始与 Beta 调整收益矩阵](evidence/b-event-heatmap.png)

[原始收益](evidence/matrix-raw.csv) · [相对 SPY](evidence/matrix-spy.csv) · [相对 QQQ](evidence/matrix-qqq.csv) · [Beta 调整](evidence/matrix-beta-adjusted.csv) · [同波动](evidence/matrix-equal-vol.csv) · [极端风险](evidence/matrix-tail.csv)

## 复核入口

[ChatGPT 复核提示](CHATGPT.md) 引用同一提交。 [预注册协议](protocol.json) 记录经济标签、阈值、模型、时序、资产池、双费率和输入指纹。 [证据清单](manifest.json) 记录每个交付文件的 SHA-256。

在本目录用 Python 3.11 与 `repro/requirements.txt` 中的版本执行以下命令。结果可与 `evidence/verification-result.json` 核对。压缩 ETF 行情、产业初次可见观测、宏观初值和固定事件定义都包含在提交中。

```sh
python -m repro.replay --delivery . --output recomputed
```
