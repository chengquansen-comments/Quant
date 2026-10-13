# 美股十大策略｜阶段七生产验收与历史补采接力记录 v7.1

- 记录时点：2026-10-13 02:18 UTC（仅对本时点有效，未来运行结果以 GitHub Actions 和归档为准）
- 冻结池：13,203 条 `us_equity` 混合资产，普通股/ETF/杠杆ETF/加密相关美股证券不拆分；不含 BTC、ETH 现货。
- 禁止改动：`source/top_10_trading_systems.md`、`strategy_registry.json`、`supplemental_assumptions_v1.json`，当前轮未修改。
- 研究性质：技术代理候选，不是正式交易信号；无已确认 Alpha；自动下单关闭。

## 已验证的代码和测试

1. [e0889c9](https://github.com/chengquansen-comments/Quant/commit/e0889c9057ad46c4103842a0a721573222cd8eeb)：阶段四完成后核对冻结队列并接力调度最多8个缺口分片，检查并发、日运行上限和成功返回 HTTP 204。
2. [f95ccfb](https://github.com/chengquansen-comments/Quant/commit/f95ccfb83dbaeecd94d1a6cbbc0a2ee2fb2d9a0f)：历史补采工作流上线时执行一次受限启动。
3. [3c88624](https://github.com/chengquansen-comments/Quant/commit/3c88624769f03e043268010e57f06516c5e6ccd0)：仅修改播报触发依据展示；真正的突破/背离/均线判断优先于ATR/研究止损字段；不改原策略条件。
4. [fe3785f](https://github.com/chengquansen-comments/Quant/commit/fe3785feeaacc5da6c2e3a2f70ec68c56dd9fffe)：新增海龟、布林带空头、MACD背离展示回归测试。
5. [最新展示测试](https://github.com/chengquansen-comments/Quant/actions/runs/38336076538)：2026-10-13 已成功，187项通过。测试不替代生产信号送达。

## 已验证的真实 Alpaca SIP 数据

- [历史补采运行 38334885370](https://github.com/chengquansen-comments/Quant/actions/runs/38334885370)：已完成分片20–27共8片，新增资产1,611条，其中1,362条合格；历史质量合格累计5,088条；累计29/64片，剩余35片。归档推送成功；全部29片无限额且同一冻结快照哈希。
- [阶段四运行 38335607278](https://github.com/chengquansen-comments/Quant/actions/runs/38335607278)：已完成，2026-10-12完整交易日口径，29片资产6,036条，4,938条同日有效筛选，未补采7,167条；662条研究候选，602只证券。
- [阶段七真实 GitHub Issue #5](https://github.com/chengquansen-comments/Quant/issues/5)：已于2026-10-13 02:13 UTC成功创建，`NEW_DAILY_RESEARCH_ISSUE_PUBLISHED`，版本SHA追溯到不可变研究播报归档。设备/邮件推送的送达尚未核实。
- 阶段四接力日志：`US_P5_CONTINUATION_DISPATCH_ACCEPTED`，剩余35片，下一批计划28–35；[新补采运行38335848782](https://github.com/chengquansen-comments/Quant/actions/runs/38335848782)已实际启动，**不能在完成前计入分片覆盖率**。

## 前瞻和限制

- `phase6_forward_protocol_v1.json` 保持冻结；最早合格市场日2026-10-14。
- 截至2026-10-13：真实前瞻密封事件0，20交易日成熟事件0；不存在已验证样本外Alpha。
- 真实下一期开盘入场，1/5/10/20交易日到期与同方向SPY比较；缺价格删失，严禁回填冒充前瞻。
- 29/64并非全池历史覆盖，且当前13,203条冻结目录不能证明历史幸存者无偏。
- 后续补采与阶段四研究使用已部署的 GitHub Actions 自动执行；需以每批真实成功、归档提交和审计输出为验收依据，不能以任务启动替代完成。
