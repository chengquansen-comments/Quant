# AI 投资时钟 3.0：局部供需周期与产业利润迁移

`ai-profit-migration@0.1.0` 完成 P0–P2，**在正式局部周期与利润联验之前停止**。七个产业环节可以分别建立可证伪的观察框架。现有数据支持个别局部供需观察与会计传导案例，尚无同一市场、同一业务口径下可重复的状态与后续利润配对。没有可识别的利润迁移、ETF 收益增量或周期互补结果。

| 阶段 | 本轮结果 | 证据 |
| --- | --- | --- |
| P0 局部经济系统 | 七个模块、49 个指标格、252 条有日期的观测。2026H1 北美八市场机房净吸纳同比 +11.7%，空置率 1.4%。当次发布支持一次「需求扩张与供给紧张」观察，前一 H1 的独立首发净吸纳值未确认，正式状态保留未知。 | [局部机制与因果图](mechanisms.md) · [数据可用性](evidence/data-availability.csv) · [来源账本](evidence/observations.csv) · [CBRE 当期发布](https://www.cbre.com/press-releases/north-american-data-center-demand-continues-to-outpace-supply-despite-record-construction-activity) |
| P1 利润迁移机制 | AWS 2025Q2 收入环比 +5.49%，运营利润 −12.01%，运营利润率下降 6.55 个百分点。这是分部未季调的会计观察，缺同一服务利用率、成本及投入资本，无法识别利润迁移或其原因。PJM 2028/29 可靠性缺口扩大至 6,831 MW，价格上限下调后出清价降至 325 美元/MW-日。 | [AWS 利润桥](evidence/profit-bridge.csv) · [AWS 两次发布](https://ir.aboutamazon.com/news-release/news-release-details/2025/Amazon-com-Announces-Second-Quarter-Results/) · [PJM 首发结果](https://insidelines.pjm.com/pjm-capacity-auction-procures-138318-mw-of-generation-resources-as-work-continues-to-address-growing-electricity-demand/) |
| P2 ETF 暴露 | 复核原 30 只 ETF 及 14 只重点标的。有半导体、机房基础设施、机器人和网络安全的行业代理。固定规格 GPU 租金、并网权、同物业 NOI、模型边际利润等七项直接交易表达缺位。 | [全池 ETF 矩阵](evidence/etf-exposure.csv) · [无法直接表达的机制](evidence/investability-gaps.csv) · [解读与重叠](mechanisms.md#etf-暴露与独立性) |
| P3–P6 验证闸门 | 0 个正式双侧状态，0 个同范围、下一完整期的利润匹配，0 个可估跨模块状态相关。仅保留描述性时间轴和跨模块覆盖矩阵。停止正式下游试验，成功层级尚未达到可重复的一级。 | [时间轴](evidence/local-state-timeline.csv) · [跨模块覆盖](evidence/cross-module-state-coverage.csv) · [各模块门槛](evidence/profit-asset-gates.csv) |

## 2.0 固定反证

沿用 `ai-clock-validation@0.1.0` 的环境标签、结果与交易日窗口。统一 AI 时钟未验证。2025 年已有同款 H100 租赁降价与机房紧张并行的证据。生产相对应用在两个有方向的局部样本中同向，未观察到理论预期的切换。价格领先通过 0/48，产业领先 15 项均未达到完整验证门槛，双时钟独立解释力不可识别。 [2.0 固定证据](https://github.com/chengquansen-comments/Quant/tree/cdb7b2e3907a21cbb3bfe1eeab37453687e4c014/docs/research/ai-all-weather/2026-12-10-clock-validation)

## 复核与复现

- [ChatGPT 复核入口](CHATGPT.md) 给出裁决证据、应核对的数值以及前瞻验收条件。
- [冻结协议](protocol.json) 规定窗口截至 2026-11-30（纽约），首发可见性从下一纽约日历日起计。历史素材及已知事件属于复查。本地协议在生成证据矩阵前冻结，见 [冻结记录](evidence/protocol-receipt.json)。
- [前瞻数据建设方案](forward-plan.md) 给出数据口径、观察频率、真正能解锁后续检验的配对条件。
- [证据清单](manifest.json) 记录交付文件校验值。公开来源转录原值可在 [来源登记](evidence/public-observations.csv) 和 [AWS 首发账本](evidence/aws-quarterly.csv) 对照。ETF 持仓快照沿用 2.0，部分日期晚于经济窗口截止日，限于 P2 截面审计。

```sh
python repro/reproduce.py --check
```

Python 3.10 及以上即可。带有上一轮提交对象的 Git 仓库可另用 `python repro/reproduce.py --extract-prior <repo>` 从固定对象复取历史输入。带日期的来源账本内保留历史标注、首发链接、按原发布披露的预测或修订及适用边界。
