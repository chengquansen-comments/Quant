# ChatGPT 复核入口

请以打开本文件的 GitHub 固定提交为准，复核 `ai-profit-migration@0.1.0`。版本范围是 AI 产业局部经济机制、利润传导和 30 只已冻结 ETF 的表达能力。使用经济数据截至 2026-11-30（纽约）。[研究总览](README.md) · [原协议](protocol.json) · [文件指纹](manifest.json)

| 核对点 | 期望读数或裁决 | 文件 |
| --- | --- | --- |
| 局部状态 | 北美八市场机房 2026H1 净吸纳同比 +11.7%、空置率 1.4%。一次发布口径观察，正式状态未知。PJM 两次远期拍卖出现可靠性容量缺口。 | [状态账本](evidence/local-state-timeline.csv) · [原始来源字段](evidence/observations.csv) |
| 产业利润传导 | AWS 2025Q2 相对 Q1 收入 +5.4874%、运营利润 −12.0118%、运营利润率 −6.5450 个百分点。7 季是单一分部会计桥接。下一完整期、同状态域利润匹配数为零。 | [AWS 桥接](evidence/profit-bridge.csv) · [检验停止条件](evidence/profit-asset-gates.csv) |
| 资产映射 | 30 只 ETF 覆盖范围已登记，七个关键局部经济变量在池中没有直接交易表达。行业映射需要再通过可重复的利润和资产收益验证。 | [暴露矩阵](evidence/etf-exposure.csv) · [可交易性缺口](evidence/investability-gaps.csv) |
| 理论裁决 | H1 局部分化有限支持。H2 并行现象存在但转移因果待证。H3、H5 不可识别。H4 保留经济与资产两道验证门槛。H6 有共同权益风险依据，宏观分散需分情景评价。 | [机制与可证伪条件](mechanisms.md) |

复核时先区分已实现经营量、发行人披露、调查、预测、单次局部观察与正式状态，再判断证据是否足以重启。历史反证仍按 [2.0 固定提交](https://github.com/chengquansen-comments/Quant/tree/cdb7b2e3907a21cbb3bfe1eeab37453687e4c014/docs/research/ai-all-weather/2026-12-10-clock-validation) 原口径保留。重点检查未来补齐的观测是否同市场、同口径且按时点可见。只有经济机制过关，才进入对应 ETF 相对收益检验。[前瞻观察表](forward-plan.md)
