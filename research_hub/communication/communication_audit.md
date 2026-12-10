# M0 现有通信审计

原 Execution 会话 `01a2602a-0b3d-74d3-8832-9cb1c1ceae3d` 通过桌面工具 `codex_app.send_message_to_thread` 送入既有 Planning 会话 `6b1a924b-f140-83e8-a510-c2ab829428cb`。`coordination.json` 预先登记了 Planning UUID。原始调用回执和 `read_thread` 都返回该标识。会话标题更改后，UUID 一直相同。四条请求的本地事件行号、工具回执和 Planning Turn ID 列在 [日志摘录](existing_message_trace.json)。

| 请求 | 实际通信 | GitHub 结果 |
|---|---|---|
| M2a 派发 | 一次原生发送，一次自动操作浏览器。首次正式 Task 的提交时间早于浏览器的 Enter 触发 | [Task](https://github.com/chengquansen-comments/Quant/commit/8c7f3d578c7e9f39fcedaa9ed07cce4ddbf4ed1a) |
| M2a 审阅 | 一次原生发送，一次自动操作浏览器。读到原生 Turn 的回复并观察到浏览器重复回合 | [Review](https://github.com/chengquansen-comments/Quant/commit/7ecfee2dc972f6d3c905bdf9e3f3fde9c4e2b5bc) · [入账](https://github.com/chengquansen-comments/Quant/commit/77d096e98e05d9e13eaca4e015a1ee63ed8b4674) |
| M2b 派发 | 一次原生发送。浏览器只定位和观察。回读到 Planning 完成并返回提交 | [Task](https://github.com/chengquansen-comments/Quant/commit/6b0c1302b544650fd2ec17a31093f1f5d768255b) |
| M2b 审阅 | 两次历史原生发送，各自触发回复。旧浏览器回退被用户终止。当前恢复前用只读探测校验 GitHub 能力 | [证据](https://github.com/chengquansen-comments/Quant/commit/3f1629f2e1d26e029f8fdae9a8304fbc6219c605) · [恢复 Review](https://github.com/chengquansen-comments/Quant/commit/f07320eb63a82b58801ead403ca13411ee0e2157) |

两次 M2a 浏览器重发都来自 Codex 的 UI 工具日志。记录中未观察到用户复制四条研究请求或搬运证据。观察到一次人工中断浏览器。GitHub 每个审计产物路径保留了一次正式添加。原始回执没有针对这些消息另行弹出权限确认的证据，历史有效授权范围无法从回执推断。

```mermaid
sequenceDiagram
    participant E as 原 Codex Execution
    participant D as Codex 桌面会话工具
    participant P as 原 ChatGPT Planning
    participant G as GitHub Research Hub
    participant C as Quant Communication Layer
    E->>D: M2a 派发与审阅、M2b 派发
    D->>P: 按 Planning UUID 发送
    opt 两条 M2a 请求另有 UI 重发
        E->>P: 通过既有会话输入并按 Enter
    end
    P->>G: 发布 Task 或 Review
    E->>G: 领取 Task 或消费 Review
    E->>G: 发布 M2b 八文件并打开审阅
    E->>D: M2b 审阅请求及一次重试
    D->>P: 投递到原会话
    P-->>D: 两次回合报告工具不可用
    C->>D: 对原会话发送固定 Schema 只读探测
    P->>G: 读取固定 Blob
    P-->>C: 返回匹配的 Blob SHA 与 required
    C->>G: 登记一次同 request_id 能力恢复预约
    C->>D: 恢复交接
    D->>P: 唤醒原 Planning
    P->>G: 发布唯一 Review
    C->>G: 核对 Review Schema、作者、证据和原提交
    C->>D: REVIEW_PUBLISHED
    D->>E: 唤醒原 Execution
    E->>G: 消费裁决且 next_task=null
    C->>G: 核对正式入账
```

## 现有能力核查

- **Research Hub 与 Skills。** 现有 Python CLI、Git 快照、租约、五类研究 Schema、八文件校验、观察器和回执消费直接复用。接收、发布、观察三个 repo Skill 已安装在研究工作树。项目观察 Skill 的 Briefing 产物可复用为可读汇报，未发现它负责此次消息发送的证据。主工作区及旧研究工作树存在其他人的改动，因此使用单独工作树开发。
- **桌面、App Server 和 SDK。** 当前桌面工具可读取并唤醒两种既有会话，执行中可观察 `active`。本机 CLI `0.174.0-alpha.17` 的 App Server 有独立 Codex 会话协议。SDK/App Server 可作为将来的 Codex 路由候选，当前未用其启动既有 ChatGPT Planning。已读取本机配置的工具和插件名称，未采集身份文件或连接凭据。 [Codex App Server 与 SDK](https://developers.openai.com/blog/codex-as-a-platform)
- **浏览器与 Dot。** M2a 两次 UI 回退有按键和可访问树记录。当前 Chrome 窗口的 AX 两次超时。桌面 UI 可看到 Dot，浏览器清单未返回 Dot 路由。四条请求的实际记录指向桌面工具和 M2a 的 UI 操作。
- **Windows 任务、Codex Automations 与 Runner。** Quant 数据中心计划任务为 Disabled，Research Lab 任务为 Ready。观察到本机八个 Codex 自动化记录，其中因子库每日复核为 PAUSED。Quant 的自托管 Runner 安装目录存在，未观察到活动的 Runner 进程或服务。GitHub 主分支有自托管工作流，研究分支未发现此交接专用工作流。
- **GitHub 权限。** 当前 Codex 会话能读同一私有分支和固定文件。插件设置回显已有 GitHub 连接、专用权限模式为允许全部操作，OAuth 范围列表为空。连接元数据无法证明每一个 Planning 回合可用。初始 M2b 两个失败回合只有模型文本。只读挑战匹配固定文件 SHA 和字段清单，复原回合又实际生成了授权路径的 GitHub 提交，分别验证了恢复后的读和写。

**复用决定**。正式投递使用原生桌面工具，GitHub 仍提供正式状态、发布和业务回执。UI 保留诊断和经授权的应急交互能力。自动预算和定时宿主能力是持续运行前的待验证项。
