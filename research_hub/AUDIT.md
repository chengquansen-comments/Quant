# M0 能力审计与 M1 架构

| 项目 | 实地核验 | 接管方式 |
| --- | --- | --- |
| 研究目录与登记 | 本机有 `data/local/market_research`、`factorhub*`、`soxs_template`、策略研究 assignments 和因子 coordination。v2.0 有冻结协议、结果和账本，v3.0 有实验、因子、失败、决策及 SHA-256 清单。 | Hub 接管指针与交接状态。沿用原目录和复算入口。 |
| Lab 后端 | 本机可列出 `internal/saas/researchauto`、`researchops`、`factorhub`。三份设计文档已定义 Lab 租约、阶段冻结、时点可见性及前瞻等级。 | 本地适配器继续计算。独立 Git 分支充当跨对话状态账本，保持各 Lab 内部任务独立。 |
| GitHub 私库 | Git 读写成功，GitHub 连接器确认私库及读写权限，固定提交可读。`gh auth status` 无登录。普通 fetch 遇本机既有损坏的 Codex checkpoint ref，指定提交且使用 noop negotiation 可正常获取。 | 用 Git fast-forward 和固定提交回执，ChatGPT 用它自身授权的连接器读写 inbox，保留按需操作。 |
| Skill 与 Briefing | 已有系统架构、上线、回测等专项 Skill。现有 `storyworld-project-status` 提供全量／增量、快照和 Briefing 范式。 | 用三个项目内 Skill 离线验证 Hub CLI，保留证据快照游标；现有专项 Skill 继续供专业研究使用。 |
| Windows 与 Actions | `H:/action-runner/.runner` 指向 Quant，历史诊断日志存在，本机无活跃 Runner.Listener/Worker 或对应服务。主分支有 Windows 自托管、schedule 与 dispatch 工作流。任务计划中 Quant-Local-Data-Center 已禁用，QuantSaaS Research Lab 为 Ready，最近一条启动返回 2147516571。 | 继续按需本地执行。Hub 未注册 Actions 工作流或唤醒本机作业。 |
| ChatGPT 调度 | 可查询到四个现有 ChatGPT 自动化，均 paused，其中三个量化主题。桌面 API 可读取量化策略审阅对话及其历史规划，能在目标对话落一条用户消息。 | 既有日程不作为新 Hub 自动调度依赖。真实试点记录区分消息送达、模型启动与 GitHub 回执。 |

## 状态所有权

Planning 从研究分支取已冻结证据，提交下一任务和审阅。Codex 通过 CLI 接收、校验、领取与续跑，本地工具读取原始行情并执行。发布器只写有界证据，使用 Git 父提交约束并发。Observer 从同一个提交计算待审、阻塞、依赖和知识，并保留可复制的审阅入口。架构登记写入 [系统总体拓扑结构](../docs/系统总体拓扑结构.md)。

本次从远端 main 的 99ba897a9 独立创建研究分支，本地工作区已有大量其他改动。新提交局限于 Hub、三个 Skill 和拓扑登记。v3.0 历史成果引用其原固定提交。

## 下一阶段门槛

1. 从 Planning 对话读固定提交的八文件证据并回写 Review。记录具体调用的送达、模型响应、GitHub 写入与本地导入回执。用低频、本次授权的人工触发完成首轮，量化记录实际人工复制次数和耗时。
2. 用三个连续的真实任务复核版本恢复、前瞻等级、冲突、失败及跨项目依赖。依次启用 Z2、因子库、AI 全天候及山寨币项目的任务登记。Z2 使用冻结日线时间。
3. 仅在实际验证事件能触发指定 Planning 对话且回执可靠后启用调度。稳定后以只读状态投影建设管理页，正式策略版本从真实注册表关联。
