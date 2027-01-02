# MS275E 从仓位检阅到调仓的 QuantSaaS 接入差距

核查日期为北京时间 2027 年 1 月 2 日。按用户现有操作方式评估。每日 05:20 只读检阅，用户明确要求调仓后立即复核并提交，仅在用户另指定时间时等待。08:00 保留为模型参考。账户、真实委托及成交不随报告发布。

**结论**　平台有账户展示、模拟决策审批和两条专项人工委托路径。现有 MS275E 的正式选择、每日计算、实仓接管、跨仓风控、净量与定价仍在平台外。平台尚不能独立完成一次三仓实盘调仓。通用 LIVE 门禁和人工专项接口相互独立。

## 1　先看一批订单能否原样提交

下表按动作检查代码能力，不涉及真实下单或账户披露。上次实际执行涉及前四类动作，只有 SOXS 增空能由专项接口按方向、数量及限价表达，且受独立授权和账户条件约束。

| 动作 | 当前专项接口 | 主要缺口 |
|---|---|---|
| ETH、SOL 各卖出平多 | 均不支持 | 需要按数量 SELL、只减仓及余量核对。撤销买单不能代替卖出平多 |
| HYPE 买入加多 | 不支持 | 缺品种许可、合约规格、双向委托及回执核对 |
| 已有 SOXS 净空时增空 | 有条件支持 | 要求单向、已有空仓、Agent 已启用增空、无其他在途。不能从零开空，也不能直接在旧单旁补同向差额 |
| ETH、SOL 买入加多 | 部分支持 | 仅接受名义上限，按最新买一折算数量，无法指定策略限价及精确数量 |
| SOXS 买入平空 | 有条件支持 | 已有空仓，专项 GTX 路径，按原请求查撤并复核余量 |
| BTC、SOXL、SPY 与第三仓 | 两条专项路径均未覆盖 | 逐合约核实准入、方向、价格数量步长、最小名义、时段和退出能力 |

## 2　从信号到回执的差距

| 环节 | 已有基础 | 迁移要求与通过条件 |
|---|---|---|
| 版本与时钟 | [唯一选择](../../runbooks/official-portfolio-review.json)、[检阅入口](../../tools/soxs_template/z8_official_review.py) 与对话定时任务 | SaaS 按授权选择一个版本，冻结配置和输入摘要。共同决策时点取纽约实际收盘与同日 UTC 20:00 较晚者。正常日、短市、假期、夏冬令时、错过运行及重复触发均要覆盖。休市复核账户，不新记收盘 |
| 数据与计算 | [市场输入](../../tools/soxs_template/z8_ms275e_inputs.py)、[信号](../../tools/soxs_template/z8_ms275e_signals.py) 依赖本地行情、市场快照和研究程序 | 把数据收集、版本校验、双成本上游延伸和缺口报警纳入任务。先核验覆盖再计算。策略计算无网络和文件读写。回放与实盘共用同一 Step，由 SaaS 调用，Lab 不下单 |
| 实仓账本 | [独立接管](../../tools/soxs_template/z8_ms275e_handoff.py) 已有连续校验，Go 有实例、信号、决策、订单等模型 | 一次性验签核对并迁入 Postgres，保留收据链、253 对调拨前净值、63 期申请、5 期释放抵扣、21 期损益尺度、风险仓龄、持仓成本、峰值、保护、卖出节奏、第三仓及未结义务。复用已批准接管，不重置、不重复分配本金 |
| 账户快照 | Agent 已上报余额与展示仓位，专项单有独立账户和方向校验 | Agent 签名采集实际权益、可用余额、账户状态、全仓标记与成本、普通单、条件单、历史订单、成交、资金费及外部资金变化。给空仓候选取价。统一时间、覆盖范围和摘要，处理分页及本平台之外的交易 |
| 风险和净量 | 本地按方向抵扣已成与未成，有限额、增强、恢复和压力计算 | 实仓、资格、模型申请、风险批准和可提交差额分列。新增先成、减仓未成时仍满足联合上限。按账户和交易对锁定在途义务。旧单超出新目标或反向时先核对终态。缺合同规格、标记价或账本证据时明确阻断 |
| 人工确认 | 现有实例可触发、批准、拒绝和修订，专项 API 按单审批 | 增加同一批计划的预览与确认。绑定账户、版本、共同日、快照、方向、数量与价格边界、有效期。确认后重新算差额，只缩量或跳过，扩大、反向或越价须重新确认。旧批次失效，双击及断线重发不能重复开仓 |
| Maker 执行 | [报价预览](../../tools/soxs_template/z8_ms275e_preview.py) 只读，两个专项接口已有部分 GTX 能力 | 建立组合共用的限价协议，先用建议价，不能保持被动才取买一或卖一。双边盘口时间不超过 2 秒。仅明确 Post Only 拒单且原号查无单时在授权边界内最多重试两次。超时先查原号。绝不降级为市价 |
| 生命周期与复核 | 单笔请求号、预占、部分成交、查询、撤单和审计已有实现 | SaaS 持久化到期、改价和重启恢复任务，LocalAgent 执行交易所操作。提交授权过期与已挂订单到期分开。撤单确认前不重挂。按交易所订单和成交标识去重，原单及替换单合并展示实收、余量、预计金额。离线时不宣称撤单成功 |
| 服务与交付 | 现有 Web 实例审批界面和服务脚本可复用 | 增加组合检阅页、订单进度及通知，显示最新成功日、快照时间和未完成原因。核实服务、普通 Agent、独立人工委托连接及版本能力。部署后不依赖聊天窗口、临时脚本或桌面任务维持交易状态 |

## 3　必须单独处理的边界

- **不能直接开放通用实盘。** `internal/saas/instance/trading.go` 对 LIVE 返回 `ErrLiveBlocked`。`internal/protocol/trade.go` 的通用指令没有组合限价及 GTX 字段，`internal/agent/exchange/binance.go` 的通用合约路径使用 MARKET。需要独立受控的组合限价命令和回报，不能只修改开关。
- **第三仓尚有本地缺口。** 续账的 allocate 遇到第三仓实有或在途即停止，净量计算要求标记价，预览只遍历前七个双核心标的。先补空仓首建、持有、旧仓未退、换仓和核心收回，再开放第三仓。BZ 继续遵守月检复评及单独确认。
- **同一仓位不可有两个写入者。** 接管时识别并核销平台外旧委托、到期任务和手工成交。以成交累计值和剩余量校对新旧系统。双轨期间只允许一个执行方，切换和回滚都先停新增、核对在途。不能把原策略持有资格迁给新策略。
- **平台管理与交易签名分离。** SaaS 持有审批及账本，LocalAgent 持有交易所凭据并签名。Postgres 为状态依据，Redis 仅缓存。新增持久化遵循 GORM AutoMigrate。真实账户和 PAPER 隔离。

## 4　按验收顺序迁移

1. **可复现版本和只读检阅。** 先收齐源码、依赖、输入版本和部署清单。用相同冻结输入逐日比对原始申请、三仓许可、风险、净量和报价。收盘续账只能成功一次。数据缺失须返回可定位的原因。
2. **四类委托的模拟闭环。** 用模拟 Agent 验收 ETH 和 SOL 平多、HYPE 加多、已有 SOXS 增空，同时测试明确拒单、超时已接单、部分成交后撤换、并发确认、资金不足及到期离线。用同一套实际订单回报格式核对整批成交金额。第三仓仍关闭。
3. **双轨只读核对后分批放开。** 在用户另行授权及实盘验收通过后才切换。先迁移已核实的核心标的，再逐步开放其他工具和第三仓。验收终点是关闭聊天窗口后，平台仍可给出一致的表格、接受人工确认、管理已批准订单并在重启后恢复对账。

## 5　核查范围

本次检查本机工作区，未启动服务、变更配置、连接交易所或提交真实委托。工作区存在未跟踪的 Go 实现。核查时远端 main 的提交 `0e9f706d5` 未含检查的两个人工 API 处理文件及相应协议，代码能力不代表部署状态。平台服务脚本返回 stopped。现有 05:20 检阅由对话任务触发，到期核销使用本机计划任务。

另做了仅加载依赖的离线对照。显式使用工作区指定的 NumPy 1.26 兼容路径时，币安仓位模块能正常导入。去掉该路径后，系统 Python 出现 NumPy 二进制兼容错误。仅凭进程退出码不能确定某次定时任务的唯一失败原因。迁移验收应覆盖冷启动、环境丢失、到期任务失败告警、可重入补偿以及成交终态再核对。脚本退出码和交易所订单终态必须分开记录。

重点核查文件包括 `internal/saas/strategyregistry/registry.go`、`internal/saas/cron/scheduler.go`、`internal/saas/api/handler_manual_um.go`、`internal/saas/api/handler_manual_limit.go`、`internal/saas/ws/manual_um.go`、`internal/saas/ws/manual_limit.go`、`internal/agent/exchange/binance_manual_um.go`、`internal/agent/exchange/binance_unified_reduce_limit.go`、`internal/protocol/manual_um.go` 和 `internal/protocol/ws.go`。人工 UM 入口当前允许盘口最多滞后 15 秒，SOXS 改价读取的盘口结构未校验交易所时间，均须按组合 2 秒要求统一。

核查时 20 项 Go 顶层测试和 28 项 Python 测试通过，覆盖现有专项委托、账户展示、模拟审批、接管与在途核对。未做真实下单验收，未将专项测试视为组合实盘通过。

```powershell
go test -p 1 -count=1 ./internal/agent/exchange ./internal/saas/api ./internal/saas/ws ./internal/saas/instance -run '^Test(ManualUM|ManualSOXS|BinanceUnifiedLimit|PaperEnvironmentAndLegacyGates|PaperApprovalSettlementIsolatedAndIdempotent|PaperExpiredReviewKeepsSignalEvidence|PaperReviewRevisionPreservesOriginal|UnifiedPositionsKeepMarketUnitsAndHedgeSides|UnifiedPositionsFailureDoesNotReturnPartialSnapshot)'
python -B -m unittest tools.soxs_template.test_z8_core_order_guard tools.soxs_template.test_z8_ms275e_official tools.soxs_template.test_z8_official_review tools.soxs_template.test_z8_ms275e_handoff
```
