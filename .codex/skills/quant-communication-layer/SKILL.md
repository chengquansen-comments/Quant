---
name: quant-communication-layer
description: Quant Research Hub 会话交接。Codex 发消息给原 ChatGPT Planning、请求派发 Task 或审阅 Review、等待及核对 GitHub 回执、处理重复发送或定时补送时使用。Also use for Quant project routing or delivery incidents.
---

# Quant Communication Layer

用户已明确交接动作和范围时，Codex 在当前回合完成以下三步。

1. **对路由并预约。** 核对授权项目、仓库、分支、原 Planning UUID 和预期产物路径，并确认本地命令指向同一仓库及分支。用 `codex_app.read_thread` 核实目标 UUID 和 `kind=chatgpt`。已有有效 GitHub 产物时直接幂等入账，其余请求沿用既有 `request_id`，或通过 Research Hub 预约一次发送。
2. **原生发送。** 通行入口为 `codex_app.send_message_to_thread`。每次有效预约只向原 UUID 发送一次，带上请求号、仓库和分支、预期产物路径。Review 再带任务版本、run ID 和固定证据 SHA。
3. **等正式回执并入账。** 立即用 `python -B -m research_hub.operations await <request_id>` 检查预约所在仓库和分支。默认每 10 秒检查一次同一请求，最多 16 次，并受预约截止时间约束。用 GitHub 正式产物完成校验和入账。完成后简报结果、回执链接及需要用户决定的事项。

**异常。** 工具不可用、目标身份不符、额度受限、发送结果不明或等待超时，先按完整原文回读目标回合并查询 GitHub，报告已确认到哪一步。只有确认原投递未成功且既有策略和授权允许时，才预约重试并复用原请求 ID。结果不明时保留原请求供继续核对。

**反向交接。** Planning 提交正式产物。后台启用后，发现、校验并通知原 Execution。匹配已有前台预约时等到截止，沿用原请求 ID 补送尚未消费的产物。Review 入账且 `next_task=null` 时结束该研究周期。后台启用遵循用户授权。

登记、暂停和回执查询参阅 [Quant Communication Layer 运行手册](https://github.com/chengquansen-comments/Quant/blob/research/quant-research-hub-v1/research_hub/communication/watch_runbook.md)。
