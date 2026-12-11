# Quant Communication Layer · 交付索引

M2b 原请求已从同一个 Planning 会话恢复，Review 通过独立校验，原 Execution 会话完成入账。入账状态为 `ACCEPTED`，`next_task=null`。已入账的三轮研究中，第三轮在此结束。

- [M2b 固定证据](https://github.com/chengquansen-comments/Quant/tree/3f1629f2e1d26e029f8fdae9a8304fbc6219c605/research_hub/projects/crypto-cycle-surface/tasks/v3-m2b-preregistration/runs/m2b-prereg-01)
- [单次恢复预约](https://github.com/chengquansen-comments/Quant/commit/21227b86e369ecf9b39131e572016cbe1186cfaf)
- [Planning 原始 Review](https://github.com/chengquansen-comments/Quant/blob/f07320eb63a82b58801ead403ca13411ee0e2157/research_hub/inbox/crypto-v3-m2b-preregistration.review.v1.json)
- [Execution 入账状态](https://github.com/chengquansen-comments/Quant/blob/3f40d2b19592203b862eef9fbe8115aa906c06a8/research_hub/projects/crypto-cycle-surface/tasks/v3-m2b-preregistration/state.json)
- [M2b 四层回执](receipts/m2b-recovery.json) · [只读能力探测](probes/m2b-github-read-native-01.json)
- [Planning 直发原 Codex 的能力探测](receipts/planning-direct-execution-probe.json)
- [M0 审计与实际时序](communication_audit.md) · [四条请求的日志摘录](existing_message_trace.json)
- [三轮触发链路和反向复用审计](three_round_transport_audit.md) · [逐轮日志、Actions 核查及只读复演](receipts/three-round-transport-audit.json)
- [本机桌面定时宿主单次唤醒与 ACK 回执](receipts/scheduled-native-ack-20261211.json)
- [M2b 历史 Review 单次端到端演练](receipts/scheduled-m2b-review-e2e-20261211.json)
- [v1.0 持续监听验收](v1_acceptance.md) · [项目登记与运维手册](watch_runbook.md) · [复用 Skill](../../.codex/skills/quant-communication-layer/SKILL.md)
- [传输清单](transport_inventory.json) · [能力矩阵](capability_matrix.json) · [Agent 能力](capability_registry.json)
- [会话路由](agent_registry.json) · [传输实现](native_transport.mjs) · [消息 Schema](communication_protocol.schema.json)
- [运行方法与边界](communication_architecture.md) · [通信策略](communication_policy.json) · [故障登记](communication_failure_registry.md)
- [测试报告](communication_test_report.json) · [测试代码](../tests/test_communication.py) · [因子库路由回执](receipts/factor-library-route.json)

## 验收

| 标准 | 进度 | 依据 |
|---|---|---|
| G0 真实机制 | 已验证 | 原 Execution 会话日志、原 Planning 回读、Git 提交及浏览器按键记录 |
| G1 原会话双向交接 | 已验证试点两条路由 | 原生投递、Planning 发布以及 Execution ACK 和正式消费 |
| G2 四层回执 | M2b 闭环已验证 | 对话 Turn、Agent Reply、Review Commit、消费 Commit |
| G3 故障恢复 | 完成 | 单次能力探测后恢复，独立 Review 已消费 |
| G4 可靠性 | 20 项 Hub 测试通过 | Git 测试仓库、SQLite 重启和边界测试。网络错误与权限等待使用测试输入 |
| G5 三轮 | 三轮正式业务闭环已入账 | 首两轮包含 Codex 操作浏览器。M2b 全程通过原生投递恢复。持续无人值守验证待完成 |
| G6 多项目 | 因子库路由及本地隔离已验证 | 同一适配器回读、历史双向发送、独立账本和暂停。因子库正式 GitHub 队列迁移待完成 |
| G7 人工成本 | 试点交接观察完成 | M2b 恢复零人工复制、搬运或权限操作。旧人工流程无可靠耗时基线 |

下一阶段在继续研究获得授权且已登记自动轮次和资源预算后，验证定时宿主对原生接口的实际调用能力。使用现有 Research Hub 队列和一次性扫描推进；稳定运行后再接入控制台。
