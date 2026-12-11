# Quant Communication Layer v1.0 验收报告

验收日期为 2026-12-11。本机 Codex 桌面定时任务「Quant Communication Layer v1.0 监听」已创建并核验为 `PAUSED`。任务 ID 为 `68f26559-4549-4dfd-b904-480451e85b2a`，预设间隔为 15 分钟。本机运行入口的关闭状态演练返回 `DISABLED`，全局和项目默认开关为关闭。启用需用户授权。

| 验收项 | 结果与证据 |
| --- | --- |
| 持续监听和新产物发现 | 同一个定时入口负责一个有界扫描。真实 Quant 远端在空缓存中建立基线。隔离 Git 测试在基线之后分别发现了新增 Task 和 Review。 |
| 多项目路由和接入 | 独立 SQLite 账本按项目隔离。测试验证共用同一分支时另一项目收不到未登记给它的产物，共享 Execution ID 和变更已绑定路由会受阻。接入登记含仓库、研究分支及两个会话 ID。 |
| 持久化和原生送达 | SQLite 保存游标、确定性请求 ID、预约源会话、接受回执、送达回合、ACK 和消费提交。桌面测试验证了单次唤醒和真实 ACK。新增宿主入口通过模拟原生工具验证了发送及持久化动作。 |
| 幂等、并发和重启 | 隔离 Git 和 SQLite 测试验证历史基线、并发预约、回退分支头、旧游标、错误目标、重开账本与原发件会话回执恢复。 |
| 探测、退避和人工控制 | 探测两端原生能力后才预约。测试验证人工暂停、发送前确认失败的有限退避和尝试耗尽。发送结果不明保留原预约，后续核对回执。 |
| 研究状态 | M2b Review 指向原提交 `f07320eb`，原消费提交为 `3f40d2b1`，核验结果为 `CONSUMED`，`next_task=null`。 [历史正式 Review 的真实端到端回执](receipts/scheduled-m2b-review-e2e-20261211.json) |
| 可复用 Skill | 登记、启用门槛、暂停、游标及回执操作已记录。Skill 元数据校验通过。 [Skill](../../.codex/skills/quant-communication-layer/SKILL.md) · [运维手册](watch_runbook.md) |

`python -B -m unittest discover -s research_hub/tests -v` 22 项通过，监听器的 2 项测试在最终并发游标检查变更后复跑通过。`node --test research_hub/tests/*.test.mjs` 6 项通过。`go list ./...` 与 `go test ./...` 通过。真实桌面验收采用已授权的历史 Review 单次演练。持续派发和第二个真实项目的启用验收等待授权。
