---
name: quant-communication-layer
description: Quant Research Hub 会话交接。Codex 发消息给原 ChatGPT Planning、请求派发 Task 或审阅 Review、等待及核对 GitHub 回执、处理重复发送或定时补送时使用。Also use for Quant project routing or delivery incidents.
---

# Quant Communication Layer

研究交接使用 ChatGPT 桌面应用的原生会话工具。GitHub 保存正式 Task、Review 和消费提交。以用户授权的项目、仓库、分支与已登记会话 UUID 为准。同一 Planning 会话可以接收多个仓库的任务，每次交接都要单独核对仓库和分支。

## Codex 发给 ChatGPT Planning

1. 从已授权的 Research Hub Task、预约、路由登记或固定回执核对项目、原仓库、分支、Planning UUID 和预期产物。核对本地工作树的 `origin` 与交接所用分支。若不一致，先定位该仓库的可信工作树。按 UUID 用 `codex_app.read_thread` 核实原会话及其 `kind=chatgpt`。会话名只供显示。
2. 查询原请求和预期 GitHub 路径。有效产物已存在时，校验并幂等入账。新请求用项目现有 Research Hub 流程预约 `request_id`、目标会话、截止时间和唯一产物路径。Review 请求同时绑定任务版本、run ID 和固定证据提交 SHA。
3. 每次取得有效发送预约后，通过 `codex_app.send_message_to_thread` 向原 Planning UUID 发一次消息。正文带原 `request_id`、仓库和分支、固定证据 SHA、预期产物路径。桌面原生工具是会话发送的唯一入口。工具不可用、身份不符、额度受限或结果不明时，停在原请求上，查询目标回合和 GitHub 后报告实际状态。
4. 发出后在当前 Codex 回合运行 `python -B -m research_hub.operations await <request_id>`。先确认该命令使用预约所在仓库和分支。首次立即检查，随后按现行策略默认每 10 秒检查同一请求，最多 16 次，并受预约截止时间约束。需要了解生成进度时，通过 `read_thread` 在原 Planning 会话按完整提示匹配对应回合。工具接受、回读送达、文本回复、GitHub 产物和消费提交分别记录。
5. 只在既有策略允许、原回合及 GitHub 均完成核对、且余额及授权满足条件时预约重试。复用原 `request_id`。当送达仍不明确时，继续回读，不重复发送。回执超时后保留原请求，后续仍核对该产物。

## ChatGPT 发起或迟到回执

Planning 提交登记仓库上的正式 Task 或 Review。项目授权并启用后，本机桌面定时宿主校验 GitHub 产物，沿用原请求 ID 唤醒已登记的 Execution 会话。已有前台预约时先让前台处理，截止后才考虑补送。前台已消费的产物只补齐回执。已消费的 Review 带 `next_task=null` 时结束该研究周期。新项目和自动派发仅在用户授权的目标、预算和间隔内启用。

登记、暂停和回执查询参阅 [Quant Communication Layer 运行手册](https://github.com/chengquansen-comments/Quant/blob/research/quant-research-hub-v1/research_hub/communication/watch_runbook.md)。
