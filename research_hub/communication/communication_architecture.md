# 通信运行方法

GitHub Research Hub 保存任务、证据、审阅和消费的正式状态。通信层保存稳定路由和交接回执。桌面 Codex 宿主调用已有 `read_thread` 与 `send_message_to_thread`。Python CLI 校验固定证据、准备发送、核对回执与观察已有状态。独立 SQLite 账本保存每个项目的发送状态，位于 `--ledger-dir` 指定的目录。Windows 试点使用 `H:/Quant/data/local/quant-research-communication`。

```mermaid
flowchart LR
    Hub[GitHub Research Hub] --> Check[校验证据与正式产物]
    Registry[Agent Registry 与授权范围] --> Guard[准备一次发送]
    Check --> Guard
    Local[(每项目 SQLite 回执账本)] <--> Guard
    Guard --> Native[Codex 桌面会话工具]
    Native <--> Planning[原 Planning 会话]
    Native <--> Execution[原 Execution 会话]
    Planning --> Hub
    Execution --> Hub
    Check --> Local
```

从仓库根目录运行。以下命令用于状态验收。

```powershell
python -B -m research_hub.communication scan crypto-cycle-surface
python -B -m research_hub.communication check-review m2b-r3-review-20261210-v1
python -B -m research_hub.communication --ledger-dir H:/Quant/data/local/quant-research-communication status crypto-cycle-surface m2b-r3-review-20261210-v1
```

## 一次投递

1. 从登记表解析 `project_id` 和收件角色，核对远端工作分支、会话 UUID 和平台。读取原会话状态及近期消息。通过 `CAPABILITY_PROBE` 核验本次动作需要的能力。对于正式审阅，验证冻结提交的八文件，核对原有预约。
2. 用 [消息 Schema](communication_protocol.schema.json) 构造最小消息。包含原请求号、固定证据和预期路径。调用 `--ledger-dir <本地目录> prepare <消息.json> --target-status idle --capability VERIFIED`。先核对 GitHub 是否已有正式产物，再在 SQLite 中原子保存发送意图。
3. 仅在拿到 `SEND_ONCE` 后用同一活跃的桌面宿主投递。按 [native_transport.mjs](native_transport.mjs) 校验目标并去重。发往 Codex 时，实例化适配器须传入发件会话的稳定 ID，形式为 `nativeTransport(tools, {sourceThreadId})`。回读匹配对应的桌面委派工具输出、源会话 ID 与完整原文，再从同一回合核对 Agent ACK。发送返回的会话 UUID 记录工具接受。使用 `receipt` 记录真实来源和原始 ID。
4. 以 `reconcile <消息.json>` 读取正式产物。验证添加提交、Schema 和固定证据绑定。通过独立通知让 Execution 消费 Review，再次核查 GitHub 的入账提交。已有有效产物时返回原提交。
5. `scan <项目>` 汇报可领取 Task、可审阅证据、既有请求、待消费产物和已结束状态。`next_task=null`、非 `ACCEPTED` 终态或试点恢复禁止下一轮时，结束该交接路径。跨项目指向需要显式授权。

本地 `pause <项目>` 和 `resume <项目>` 控制该账本。Agent 的暂停状态来自路由配置。历史回执和 GitHub 已有提交在暂停后仍可检查。传输结果不确定时，`SENDING` 跨进程保留。先核对原会话及产物。只有来源为 `confirmed-not-delivered` 的回执可以进入有限退避。Agent 正在运行、权限等待、能力未知、过期、已发送或已有产物时，均返回对应状态供宿主处理。

## 恢复与备用证据

`reserve-recovery <原请求号> <能力探测回执.json>` 只接受通信策略中明确列出的恢复请求，检查绑定的原会话、先前重试截止时间、最新探测的文件 SHA 及字段、目标空闲状态和既有正式产物。Git 分支快照预约只能写入一次。保留原 request_id，过期后以回读和正式产物为准。

`export-evidence <原请求号> <新文件.zip>` 从 Git 固定提交逐字节导出八文件，保留原路径，生成逐文件 SHA-256、源提交与输入输出哈希。原有目标路径不会被覆盖。审阅仍由 Planning 自己完成。

当前原生适配器运行在具有桌面工具的 Codex 上下文。独立 Shell 可检验、记录和扫描。原生工具列表没有向独立 Shell 提供 ChatGPT 唤醒接口。未启动持续进程或定时任务。自动轮次为零，研究预算登记为待授权。因子库沿用现有工作区队列，新增通信路由只做回读验证，保持项目通信暂停。

用户选择让 Planning 主动发起对原 Codex 的直接通知。原 Planning 会话在一次无副作用探测中报告 `read_thread` 与 `send_message_to_thread` 的搜索结果为空。原 Execution 会话未发现测试请求或 ACK。插件目录检索未找到暴露这两个工具的可安装项。该回合的直发能力标为 `BLOCKED`，待既有 Planning 会话有可用的受支持发送工具时复测同一条仅 ACK 的路由。正式交接仍使用固定 GitHub 提交。 [探测回执](receipts/planning-direct-execution-probe.json)
