# Research Hub 数据契约 v1.0.0

研究协作按 v3.0 运作。Task 粒度为独立工作包，包内授权的常规实验可连续开展。阶段进展使用非阻塞 BRIEFING，正式审阅用于实质性决策。 [自主研究与通信协议 v3.0](communication/research_interaction_v3.md)

五类信封都包含 `protocol_version` 和 `project_id`。目标由项目和 `objective_version` 定位。工作包与其冻结 Task ID 永久绑定，变更该冻结定义须遵循现有版本规则。授权范围内的探索变体属于原工作包。结果由项目、任务和 `run_id` 定位。审阅由项目、任务和 `review_id` 定位。知识由项目、`knowledge_id` 和 `knowledge_version` 定位。[Schema](schemas/) 可用 `python -B -m research_hub schema task` 重建。CLI 在校验 Schema 后还检查版本引用、唯一性及状态条件。

## 正式工作包的两个 Loop

1. Planning 把目标和任务写入 `research_hub/inbox/`，使用唯一文件名，附带冻结的项目引用。使用 GitHub 连接器可直接写研究分支。如连接器只读，在 ChatGPT 输出结构化任务，由接收 Skill 提交。
2. 接收 Skill 运行 `objective @research_hub/inbox/<objective>.json` 和 `submit @research_hub/inbox/<task>.json --actor codex`。如果目标已经登记，仅提交任务。CLI 命令前缀均为 `python -B -m research_hub`。
3. 查询 `status <project> <task>`，然后 `claim <project> <task> --version <version> --rev <revision> --op <unique-operation> --actor <worker>`。领取回执的 `lease` 是围栏标识。用当前版本、修订号、唯一操作 ID、执行者和 `--lease` 来 start、checkpoint、heartbeat、fail 或 publish。
4. 在独立目录执行冻结实验。命令需由执行方按任务设计选择，并服从租约期限及 stop condition。checkpoint 先原子写本地检查点，再传 SHA-256。恢复者核对摘要后从上一个完成边界继续，缺少文件时报告缺口并从允许的实验边界重试。每段在执行前读租约状态，运行时间限制短于剩余租约。
5. 工作包内按授权推进，常规进展可批量归档和发 BRIEFING。正式阶段成果用 `publish <project> <task> <bundle-dir> ...` 同批发布八份文件并进入 RESULT_READY。接收方用 `verify <project> <task> <run>` 核验。在需要实质性裁决的正式节点，由协调者以 `open-review` 转入 UNDER_REVIEW。
6. Planning 从固定 GitHub 提交读取八份证据，审阅中的引用必须包括已读的 `results.json`。写唯一 inbox 审阅 JSON。协调者运行 `review <project> <task> @research_hub/inbox/<review>.json --version ... --rev ... --op ... --actor <reviewer>`。执行者和审阅者使用不同身份标签。审阅保存为决策，`next_task` 指向拟提交的下一任务，`null` 表示没有续项。作者如另有下一任务，需仍提交完整定义。

## 状态与恢复

```text
PENDING → CLAIMED → RUNNING → RESULT_READY → UNDER_REVIEW
                                            → ACCEPTED / REJECTED / CONDITIONAL / BLOCKED / STOPPED
```

执行失败可退回 PENDING 或耗尽尝试进入 BLOCKED。仅过期租约可回收，回收递增尝试次数并换围栏，保留最近一次检查点。cancel 终结等待或运行中的任务，expire 显式结算截止日期和已耗尽的过期尝试。依赖任务应先提交，领取时必须已经 ACCEPTED。修订冲突应复查。网络失败重发原操作 ID 和完整输入，得到当前状态和幂等回执。每次命令只读一个远端分支快照，使用独立 Git index 构建提交并 fast-forward 推送。推送同时匹配预期旧 SHA，仅在已读取的父提交上快进。竞争者或已移除的引用无法被旧状态覆盖。已完成任务一律通过新任务 ID 派生。没有定时轮询。

本地执行器负责超时中断和清理。Git 租约约束远端状态与发布，运行中的本地进程需在阶段边界合作式停止。状态、已接收对象、运行包与原始 inbox 均可由固定提交复查。当前采用受信任的 GitHub 写入者权限；身份标签并非独立认证，直接修改状态文件会绕开 CLI。只向研究参与者开放写权限。

## 数据与完整性

证据包只采集约定的 UTF-8 文件，单文件 256 KiB 以内，包含 README、结构化结果与任务、最小证据 CSV、数据清单、复算命令、局限和账本。发布前人工检查数据级别和凭证，再由 CLI 过滤常见密钥、二进制内容、超限文件和 CSV 公式。大型材料通过授权 GitHub 产物固定链接引用。原始行情库、高频数据及交易凭证保留在本地。

摘要为 SHA-256。按文件名索引其原始字节 SHA-256，索引以排序键、两空格缩进、UTF-8 和末尾 LF 序列化后再计算摘要。input_hash 的索引覆盖 protocol.json 和 data_manifest.json。output_hash 的索引覆盖八份文件，计算时将 results.json 移除 output_hash 后同样序列化。各输入来源在 data_manifest.json 给出独立哈希。source_refs 与依赖记录锁定原版本。审阅时重算八文件摘要。

## 观察与知识

`brief` 返回项目、目标、任务、待审、阻塞、依赖、结果路径、审阅、下一任务及知识。保存返回的 head 并用 `brief --since <head>` 获取增量。知识支持 `brief --knowledge <关键词>`，包括失败试验和证据不足的条目。等级区分经济假设、历史描述、已见滚动、冻结留出、独立前瞻、已证伪和证据不足。外部观点按假设登记。
