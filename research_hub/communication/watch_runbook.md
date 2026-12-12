# Quant Communication Layer v1.0

本机 Codex 桌面定时宿主负责 GitHub 到原 Execution 会话的通知。它每次执行一个有界扫描，使用桌面原生发送和回读接口。Execution 到 Planning 的审阅申请仍使用项目既有的原生通路。GitHub 保留研究状态的正式记录，SQLite 保存通信运行状态。

## 登记项目

在可信本机工作树的 [watch_routes.json](watch_routes.json) 中为项目登记仓库、研究分支及两个既有会话。项目键与产物的 `project_id` 一致。每个项目使用独立的 Execution 会话。规划会话默认为 ChatGPT，Task 的 `author` 与 Review 的 `reviewer` 默认为 `chatgpt-planning`，其他身份可通过 `planning_platform` 和 `planning_author` 登记。研究分支沿用 Research Hub 的 `research_hub/inbox/`、协议和状态目录。

```json
{
  "version": "1.0",
  "enabled": false,
  "projects": {
    "example-project": {
      "repository": "owner/repository",
      "branch": "research/example",
      "planning_conversation": "00000000-0000-4000-8000-000000000001",
      "execution_conversation": "00000000-0000-4000-8000-000000000002"
    }
  }
}
```

授权后才打开全局和对应项目的 `enabled`。`max_tasks` 限制此项目首次预约的 Task 数，`max_notifications` 限制首次预约的 Task 和 Review 总数。二者默认是零，按项目账本累计。可选配置 `max_attempts`、`retry_seconds`、`ack_timeout_seconds`，默认分别为 2 次、300 秒和 1800 秒。发送预算受本机授权配置约束，GitHub 产物无法开启派发或改变会话路由。

首次获准扫描把远端当前 HEAD 保存为基线。之后新增的正式 Task 和 Review 可被发现。仓库、分支或会话 ID 改变时，旧游标和旧发件意图不会自动迁移。远端 HEAD 偏离游标历史，以及原始产物被改写时，该项目停止扫描并保留游标。各项目使用独立账本。Git 访问沿用宿主已授权的凭据。

## 桌面定时入口

桌面定时任务以本机方式运行。在任务提示中调用 `functions.exec` 执行以下代码。使用可信工作树的绝对路径，`stateDir` 应置于持久化本机数据目录。桌面任务的扫描间隔可独立配置。此安装预设每 15 分钟检查一次，日程当前暂停。

```javascript
const workdir = "H:/Quant-communication-layer";
const stateDir = "H:/Quant/data/local/quant-research-communication";
const paths = ["research_hub/communication/native_transport.mjs", "research_hub/communication/scheduled_runner.mjs"];
const sources = await Promise.all(paths.map(path => tools.exec_command({
  cmd: "Get-Content -Raw -LiteralPath '" + path + "'", workdir, max_output_tokens: 14000,
})));
for (const source of sources) if (source.exit_code !== 0) throw new Error("无法读取本机通信代码");
const code = sources.map(source => source.output.replace(/\bexport (?=(async )?function )/g, "")).join("\n");
const {nativeTransport, runScheduledTick} = new Function(code + "\nreturn {nativeTransport, runScheduledTick};")();
text(await runScheduledTick(tools, nativeTransport, {workdir, stateDir}));
```

对已授权项目，宿主检查两个会话的稳定 ID、平台类型和原生工具。它对每个项目最多开始一个新发送。Execution 通过已登记的任务接收或 Review 消费流程处理正式产物，返回独立一行 `ACK <request_id>`。Planning 的后续研究安排继续遵循项目已有通路和正式 Review，`next_task=null` 时结束。

## Codex 主动请求后的等待

先核对预约所在的仓库、研究分支、Planning UUID 和产物路径。相同 Planning 会话可以服务多个仓库。发件和回读均通过桌面原生会话工具。原生工具异常或发送结果不明时，核对同一请求的目标回合与 GitHub 产物，再按现有预约规则决定如何处理。

Codex 完成请求预约并原生发送到 Planning 后，在当前执行回合立即运行 `python -B -m research_hub.operations await <request_id>`。首次立即检查，之后默认每 10 秒检查一次同一请求的 GitHub 回执，最多 16 次。原生回读按完整原文匹配 Planning 回合，可以查看该回合的状态和是否已有回复。正式入账以校验后的 GitHub 产物为准。

桌面定时宿主发现与预约匹配的产物时，沿用原 `request_id`，将该产物留给前台到预约截止。已获准的重试或恢复窗口也计入截止时间。前台完成消费后，监听器记录消费提交。截止后仍未消费的产物才进入后台通知，项目启用、暂停和发送预算等门槛继续生效。ChatGPT 独立发布的产物沿用后台发现流程。

## 查询、暂停和恢复

下列命令在可信工作树的 PowerShell 执行。协议参数使用十六进制传给 CLI，避免 Shell 改写消息。按单条请求查询时，把 `request` 添加到 JSON。

```powershell
$stateDir = 'H:/Quant/data/local/quant-research-communication'
$project = @{ project = 'crypto-cycle-surface' }
$payload = [Convert]::ToHexString([Text.Encoding]::UTF8.GetBytes(($project | ConvertTo-Json -Compress)))
python -B -m research_hub.communication.watcher --state-dir $stateDir status $payload
python -B -m research_hub.communication.watcher --state-dir $stateDir pause $payload
python -B -m research_hub.communication.watcher --state-dir $stateDir resume $payload
```

人工暂停阻止新的发送预约。已经开始的原生调用可从接收回执核对。进程重启后用已记录的源会话和完整消息重新匹配原生委派，同一个 GitHub 产物只有一个确定性的请求号。原生工具接受、送达、正式 ACK 和消费提交分别可查。记录消费以 GitHub 为准，Task 的消费表示已正式登记。

只对已确认停在原生发送调用之前的失败退避重试。调用结果不明时保留发送意图并继续核对回执，超过等待时限后由运维核对源会话、目标会话和 GitHub。自动查询使用桌面工具的近期回合窗口，超出窗口的回执可从会话历史核对。核对结果无法证明未投递时，保留原发送意图。
