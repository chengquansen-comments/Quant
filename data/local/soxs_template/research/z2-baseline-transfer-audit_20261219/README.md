# 正式 Z2 v1.3.0 依赖性审计 · 第一阶段

2021-10-06 至 2026-12-10，共 1301 个纽约共同收盘。正式信号净值逐日对账，早期含代理。挂单成交策略另行核算。五次调拨跳过的结果均与前一轮冻结证据相符。每次干预后重新按原规则调拨。单次只做一半，余下部分等待下次正常检查。

## 调拨路径

2025-09-02 信号在 09-03 将主成本加密份额从归位前 79.24% 降至 35%。之后 60 个共同交易日，加密收益 −26.35%，V7 收益 +112.41%。跳过此笔的组合在第 60 个共同收盘已落后 37.41%，期末落后 47.22%。只推迟一日则期末落后 4.82%。

另一处敏感点在 2023-07-05。仅此笔推迟一日，至 2024-01-02 加密份额相对 54.05% 目标的偏离从 26.14 点降到 24.38 点，跨过 25 点触发边界。主成本随后错过 2025 年 9 月调拨，期末少 50.04%。压力成本仍触发该次调拨，期末少 13.16%。可从账本 marks 的子仓净值与原始日期计算首次归位后的份额漂移。

## 加密保护

固定正式保护信号日历，分别关闭底部跌压的额外限额、加密临时保护、周收盘保护，全组合重新执行外层。去掉跌压仍保留均线约束。关闭临时保护后主压成本终值增加 3.09%／3.85%，最大回撤加深约 0.09／0.08 个百分点。去掉底部跌压使组合最大回撤升至 31.19%／31.74%，且主成本下调拨日期改变。保留周保护的期末优势约半个百分点。

## 验收状态

这是对既有正式策略的历史反事实诊断。五次事件共享后续路径，禁止将期末差额相加。完整历史选型试验族、独立危机与冻结前瞻证据不足，无法给正式版签发 PBO、DSR 和样本外通过结论。关闭临时保护仅在 10 个半年窗中胜出 5 个（首端）、7 个（末端），首端低于 60%。稳健性标准继续适用。后续优先验证调拨边界敏感性，分离固定调拨日与重新触发的影响。登记后新数据单列观察。

- [调拨全表](report.md) · [逐事件与分窗](results.json) · [账本](ledger.json) · [协议](protocol.json) · [代码](../../../../../tools/soxs_template/z2_baseline_transfer_audit.py) · [HTML](../../backtest_catalog/z2-baseline-transfer-audit_20261219/backtest.html) · [绑定](../../backtest_catalog/z2-baseline-transfer-audit_20261219/backtest_record.json)
- [保护全表](../z2-baseline-protection-audit_20261219/report.md) · [逐项结果](../z2-baseline-protection-audit_20261219/results.json) · [账本](../z2-baseline-protection-audit_20261219/ledger.json) · [协议](../z2-baseline-protection-audit_20261219/protocol.json) · [代码](../../../../../tools/soxs_template/z2_baseline_protection_audit.py) · [HTML](../../backtest_catalog/z2-baseline-protection-audit_20261219/backtest.html) · [绑定](../../backtest_catalog/z2-baseline-protection-audit_20261219/backtest_record.json)

在具备冻结输入的工作区运行 `python -X utf8 -m tools.soxs_template.z2_baseline_transfer_audit` 和 `python -X utf8 -m tools.soxs_template.z2_baseline_protection_audit`。
