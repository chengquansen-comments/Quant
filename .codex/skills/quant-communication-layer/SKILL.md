---
name: quant-communication-layer
description: Quant Research Hub v3 研究交接。发目标、进展 Briefing、关键决策、阻塞或终局结果给原 Planning 或 Execution、核对 GitHub 回执、定位通信异常时使用。
---

# Quant Communication Layer

在已授权工作包内，Execution 连续进行实验、参数邻域、消融、归因和跨链复用。保留尝试和失败。L1 可探索，L2 在验证前冻结候选和门槛，L3 晋级及生产变更须明确授权。既有冻结范围和停止条件有效。按 [v3.0 协议](https://github.com/chengquansen-comments/Quant/blob/research/quant-research-hub-v1/research_hub/communication/research_interaction_v3.md) 选择消息：

- `OBJECTIVE`、`DECISION` 核对实际送达及对应 GitHub 正式记录。
- `BRIEFING` 批量附证据，发出后继续原授权内的研究。
- `DECISION_REQUEST` 只为实质性决策而发。只等待依赖决定的部分。正式证据评审沿用现有 Review。
- `BLOCKED` 仅报告真实阻塞。`FINAL_RESULT` 汇总证据、局限、候选或停止结论。

交接动作已获得授权时，按三步处理。

1. **核对并去重。** 核对项目、仓库、分支、工作包和已登记目标 UUID，使用 `read_thread` 验证平台和会话。正式 Task 或 Review 已存在时直接校验并幂等处理。其余消息沿用稳定 `message_id`，正式请求使用既有预约和 `request_id`。
2. **原生发送。** 通过 `codex_app.send_message_to_thread` 向原会话发一次，附消息 ID、工作包和固定证据链接。正式请求同时说明预期产物，Review 请求再附任务版本及 run ID。
3. **按语义跟进。** BRIEFING 发出即可继续。关键目标和决定通过原会话确认实际送达。仅对所依赖的正式 Task 或 Review，可在预约仓库和分支中用 `python -B -m research_hub.operations await <request_id>` 等待，并以校验后的 GitHub 产物入账。

**异常。** 工具不可用、目标身份不符、额度受限、发送结果不明或等待超时，先按完整原文回读目标回合并查询 GitHub，报告已确认到哪一步。只有确认原投递未成功且既有策略和授权允许时，才预约重试并复用原请求 ID。结果不明时保留原请求供继续核对。

**反向交接。** 已授权并启用的后台只补送登记分支中的正式产物，沿用原请求 ID。匹配前台预约的产物在截止后才考虑补送。Review 入账且 `next_task=null` 时结束该研究周期。后台恢复执行须有实际调度能力和有效授权。

登记、暂停和回执查询参阅 [Quant Communication Layer 运行手册](https://github.com/chengquansen-comments/Quant/blob/research/quant-research-hub-v1/research_hub/communication/watch_runbook.md)。
