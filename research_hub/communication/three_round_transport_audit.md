# 三轮研究的真实触发链路与反向复用

## 审计结论

实际调用是桌面宿主暴露的 `mcp__codex_app__send_message_to_thread`。三轮日志中的服务名是 `codex_app`，MCP 服务回执标识为 `codex-app-tools` v0.1.0。调用按稳定的 `threadId=6b1a924b-f140-83e8-a510-c2ab829428cb` 定位原 ChatGPT Planning，消息接受后用 `read_thread` 核对对应回合。返回 `threadId` 表示原生调用已接受。生成和完成需要另行核对回合或正式产物。桌面工具宿主能向原 Codex Execution 发送并启动回合，回执已在同一真实 M2b 审阅交接中验证。

GitHub 保存 Task、八文件证据、Review、正式研究状态和消费记录，也保存后加的请求预约。实际投递正文及回合输入出现在桌面会话及 Codex 记录。九个正式 Task、证据和 Review 提交的 GitHub Actions `push` 查询均为零。逐轮触发顺序由原生日志或实际前端操作解释。仓库 webhook 设置未取得独立清单，Actions 查询的范围是选定提交和 `push` 事件。 [三轮日志与复演回执](receipts/three-round-transport-audit.json)

## 三轮时间线

下表为 2026-12-10 北京时间，省略毫秒。

| 轮次 | Codex → 原 Planning | GitHub 与反向交接 |
|---|---|---|
| 第一轮证据审计 | 21:44:25 原生派发调用接受，回读看到消息。发布 Task 的回复出现在原会话的另一条用户回合，发送者未核实。21:58:22 原生审阅请求接受，22:00 回读仍无回复。22:02:27，Codex 在原 Chrome 会话按 Enter 提交短触发，随后观察到生成。 | Task 于 21:50:04 发布，活跃的 Codex 读取后在 21:53:31 登记。Review 于 22:03:40 发布、22:03:42 被 Codex 查到、22:04:10 入账。 [首轮回执](../DELIVERY.md) |
| 第二轮 M2a | 22:46:59 原生派发。Task 于 22:47:51 发布，早于 22:48:01 的 UI 重发。22:54:34 原生审阅调用接受。22:55:05 Codex 另行进行 UI 重发。原生审阅回合有回复并给出正式提交，UI 回合也观察到生成。 | 唯一正式 Review 于 22:55:31 发布。仍在运行的原 Codex 读取后通过 `handoff review` 于 22:56:34 入账。 [M2a Task](https://github.com/chengquansen-comments/Quant/commit/8c7f3d578c7e9f39fcedaa9ed07cce4ddbf4ed1a) · [M2a Review](https://github.com/chengquansen-comments/Quant/commit/7ecfee2dc972f6d3c905bdf9e3f3fde9c4e2b5bc) · [M2a 入账](https://github.com/chengquansen-comments/Quant/commit/77d096e98e05d9e13eaca4e015a1ee63ed8b4674) |
| 第三轮 M2b | 22:57:05 原生派发，22:57:58 Task 发布。浏览器日志只有定位和观察。23:03、23:07 的两次原生审阅均有 Planning 回复，回合自述无法调用 GitHub。能力探测通过后，23:24:58 通信层原生触发同一 Planning。 | 23:25:56 Review 发布，23:26:34 通信层主动查到文件。23:27:53 通信层调用同一桌面工具向原 Execution 发出 `REVIEW_PUBLISHED`。接收端记录回合启动和委派输入。23:28:39 正式入账，`next_task=null`。 [M2b Task](https://github.com/chengquansen-comments/Quant/commit/6b0c1302b544650fd2ec17a31093f1f5d768255b) · [M2b Review](https://github.com/chengquansen-comments/Quant/commit/f07320eb63a82b58801ead403ca13411ee0e2157) · [M2b 入账](https://github.com/chengquansen-comments/Quant/commit/3f40d2b19592203b862eef9fbe8115aa906c06a8) |

第一轮 Chrome 的短触发和 M2a 的重复操作属于已有 UI 路径。原生 M2a 派发、M2b 派发和 M2b 恢复回合均有原生投递后生成正式产物的证据。M2b 两次早期失败发生在 Planning 已回复之后，历史工具调用未出现在可访问的回执中。

## 反向能力和当前缺口

1. **桌面工具的目标接口支持反向。** M2b 的原 Execution `hostId=local`、`threadId=01a2602a-0b3d-74d3-8832-9cb1c1ceae3d`。接收端 rollout 第 1188 行是 `task_started`，第 1190 行是 `namespace=codex_app`、`name=send_message_to_thread` 的 `function_call_output`。其 `codex_delegation` 封套包含通信层的源会话 ID 和原始 `REVIEW_PUBLISHED` 输入。只读复演用 `read_thread(includeOutputs=true)` 得到同一委派条目，源会话和消息全文一致，随后核对同回合 ACK 和入账 SHA。 [M2b 四层回执](receipts/m2b-recovery.json) · [接收侧复演](receipts/three-round-transport-audit.json)
2. **原 Planning 直接发给 Codex 受工具暴露限制。** 上一次只读能力探测的 Planning 回复报告工具搜索为空，目标 Execution 历史没有测试消息。权限查询和目录检索没有找到可在该会话启用相应工具的入口。当前证据指向会话工具暴露；没有执行到发送阶段，无法归因为目标仓库权限或发送授权拒绝。 [直发探测](receipts/planning-direct-execution-probe.json)
3. **GitHub 写入后自动触发缺少运行中的监听宿主。** 分支的工作流没有匹配此交接的处理器，本机现有任务和 Codex 自动化中未见 Research Hub 唤醒任务，未观察到运行中的 Actions Runner。已有 `brief --since` 和 `communication scan` 由调用者启动后读取 GitHub 快照、生成结果并退出。当前策略的 `automatic_runs_enabled=false`，自动轮次上限为零。未验证定时宿主是否暴露同一个桌面工具及相应授权。 [触发策略](communication_policy.json) · [观察器代码](orchestration.py)
4. **现有送达匹配有一个反向可靠性缺口。** `native_transport.mjs` 只匹配 `userMessage.content.text`，默认回读也未请求工具输出。它对已入账的 M2b 反向消息实际返回 `UNCONFIRMED`，同期 ACK 检查成功。真实 Codex 委派在 `functionCallOutput.output.text`，读取必须保留工具输出并绑定源会话与消息标识。仅因当前匹配器未找到普通用户消息而重发，可能产生重复回合。 [适配器](native_transport.mjs) · [只读复演回执](receipts/three-round-transport-audit.json)

## 最小复用

固定历史提交的只读复演已完成。三份 Task 均由原 `brief --since` 的 `inbox_refs` 发现并通过 Schema 校验，三份 Review 均被原 `handoff` 逻辑识别并返回各自原始消费提交。M2b 观察器在三个原始提交依次给出 `RECONCILE_EXISTING_REQUEST`、`REVIEW_PUBLISHED`、`CLOSED`。现有 `communication scan` 以已登记任务状态为入口，新发布但尚未登记的 Task 可由 `brief --since` 提供候选。

后续只需在可调用桌面工具的现有宿主中接上这一入口。宿主按研究分支提交游标检查新增 inbox 文件，复用原校验和账本，按登记的 Execution UUID 调用已有通知接口。先用无副作用 ACK 验证定时宿主的工具可见性、授权与委派回执。再按已批准范围启用自动派发。当前审计使用历史真实投递和只读复演，提交内容限于审计资料。
