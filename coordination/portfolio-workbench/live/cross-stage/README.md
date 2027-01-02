# MS275E 跨阶段开发验收

2027-01-02 · QuantSaaS · Z8.MS275E@0.1.0

**非交易工程验收通过，L1–L6 共 16/16。实盘验收未通过。** 两个结果独立计算。用户仍须逐批确认。此轮没有启动生产交易服务、开通实盘、下单、改撤或划拨。

[逐项证据](results.json) · [冻结清单](../criteria.json) · [只读证据接口](../evidence.md) · [前次缺口](../acceptance-20270102-1308/README.md)

## 每轮执行规则

1. 发现并执行全部 16 项，逐项收集真实 Go 测试事件。前一关缺成交或授权时，后续环节继续做工程检查。缺项、跳过子项、重复测试结果、越权或日志篡改都不能通过。
2. 用临时 PostgreSQL 库执行交易预占、停止、恢复和终态结算。普通 Go 测试可使用 SQLite 运行基本回归，这种结果不能单独通过 PostgreSQL 专项。在本机另核已封存的只读采集、手动与即时任务的两份原始资料和成交历史。
3. 重跑前端合同、类型检查、账户页面静态检查、构建以及浏览器与临时后端的联调。失败项进入 work_queue，等待真实生产事件的项目进入 external_queue。失败优先修复，不能按通过数跳过硬约束。
4. 保留原 L0–L6 实盘放行顺序。非交易结果由 preflight 独立复核。final 还需要真实生产材料、原始记录归属和前置关卡。审核程序只有读取和检查能力。

## 16 个具名场景

| 阶段 | Go 测试名去掉共同前缀 TestPortfolioLive | 验证的行为 |
|---|---|---|
| L1 | ReadOnlySource | 登录归属、错误绑定、实仓与信号异时、已存真实观察重算及未来信号拒绝 |
| L1 | ScheduleAndNoProjection | 无预制投影的调度、手动复核、05:20 边界、休市、重启幂等和离线阻断 |
| L1 | HistoryCoverage | 普通单、条件单、历史漏页、费用与库存资料、重复成交和未成量 |
| L2 | PairedReviews | 控制时钟驱动两个相邻共同日，对原生分配结果另用精确算术计算数量，核对手动和定时输出 |
| L2 | DatedCapitalAndRisk | 指定日独立复利、真实权益调拨、压力和可用保证金、断期阻断 |
| L2 | FrontendParity | 将真实 Gin 接口的合成账户响应交给前端 TypeScript 核对，拒绝错版、错日、残旧预览和执行模式漂移 |
| L3 | ProductionIsolation | 未开通权限时拒绝模拟越权，检查五类交易及持仓副作用 |
| L3 | CapabilityMatrix | ETH、SOL、HYPE 开平多，SOXS 已有空仓增减空。检查最小量、最大量、步长、方向、单向仓、Maker 限制 |
| L3 | PostgresReservations | 八个并发请求竞争同一可用预算，只有一笔可成功预占。重复提交不重复扣减 |
| L3 | EmergencyStopAndRollback | 停止新增、跨连接恢复、旧写入方拒写、预占保留和恢复幂等 |
| L4 | ExplicitScope | 账户、所有者、实例、登记、发布、程序开关、逐批授权、金额和方向 |
| L4 | StaleApprovalAndReplay | 预览内容与编号绑定，防止旧版重放、撤销后复用和确认后放量 |
| L5 | MakerAndUnknownOrder | 建议价先挂、盘口保护、2 秒时效、原号查询、明确拒绝且核实无单后最多两次重定价 |
| L5 | ActualFillsAndLimits | 以受控成交事件复核原单与替换单、成交量、金额、费用、重复回报、超限与未知状态 |
| L6 | TerminalSettlement | 终态完整性、期末权益、资金费、外部转移、成交与持仓核对、按实际创建日处理到期 |
| L6 | NextReviewNoDuplicate | 未决义务不释放预算，重启后按原批次结算，篡改期初记录或跨批重放被拒绝 |

**证据边界**。L1 包含真实只读资料的留档重算。两日连续、前端、八方向和审批成交路径还使用了受控行情、合成账户与故障注入。L4 的批准对象仅在测试进程创建。L5、L6 的模拟回报不计作本次真实交易。过去的真实成交只用于库存和对账核验。生产数据缺口仍在，工作台未连接任何新的实盘发送端。独立部署时还需各服务在受控数据库中提供对应来源记录，见[证据边界](../evidence.md)。

## 发现并修复的问题

- 初次到期边界测试将北京时间早上八点前 32 小时错算成前天。按真实日历修正预期，增加昨日零点前一毫秒、当日零点和 07:59 的反例。
- 第一次临时 PostgreSQL 联调时，旧列名与数据库保留字冲突，预占、恢复与下轮防重三个用例失败。其余 13 项仍执行。GORM 显式映射 consent_id 后，三个用例全部通过。
- 审批编号不变时仍须拒绝内容变化。新增完整预览绑定，并持久化原始预览。结算必须匹配批准时的起始权益和原始持仓。加入对账等式本身成立但起始数据被换过的反例。
- 独立目录第一次离线准备缺 TypeScript 缓存。按锁定版本和校验值补齐包缓存后，新目录离线复跑 16 项通过。开发环境的临时库在每次结束时停止。

## 复验方式

在完整工作区执行以下命令。前两条用于开发和非交易验收，最后一条单独复核实盘证据。缺少真实批准或交易时 final 返回 2。不能为取证制造交易。

```powershell
./scripts/check-portfolio-live.ps1 -Action run
./scripts/check-portfolio-live.ps1 -Action preflight
./scripts/check-portfolio-live.ps1 -Action final
```

另提供[独立源码复验器](verify-source.py)和[新增文件摘要及依赖锁](inputs.json)。在 Windows x64 上，先按 [S06 安装说明](../../s06.md)准备干净安装及其依赖目录。用项目版本的 Python、Go、Node、npm 和本机 PostgreSQL 工具，运行下列命令。选一个不存在的安装目录。npm 缓存已含锁定的 TypeScript 6.0.3 时可加 `--offline`。

```powershell
python -I -B coordination/portfolio-workbench/live/cross-stage/verify-source.py --target <新目录> --paper-install <已验S06目录> --pg-bin <PostgreSQL工具目录>
```

该复验使用冻结的 S06 源码包和列出的新增源码，不读取私有账户文件，不拥有生产权限。它是第二份独立工程复验，不能替代完整工作区的真实只读证据与浏览器联调。

## 源码索引

- [PowerShell 入口](../../../../scripts/check-portfolio-live.ps1) · [验收执行与判定](../../../../scripts/portfolio_live_loop/run.py) · [跨阶段与隔离环境](../../../../scripts/portfolio_live_loop/cross.py) · [反例测试](../../../../scripts/portfolio_live_loop/test_cross.py)
- [L1–L2](../../../../internal/saas/api/live_inputs_test.go) · [L3–L4](../../../../internal/saas/api/live_approval_test.go) · [L5–L6](../../../../internal/saas/api/live_settlement_test.go) · [证据绑定](../../../../internal/saas/api/live_evidence_test.go) · [前端校验](../../../../web-frontend/tests/live-parity.mjs)
- [审批校验](../../../../internal/saas/rebalance/approval.go) · [PostgreSQL 预占与恢复](../../../../internal/saas/rebalance/ledger.go) · [终态对账](../../../../internal/saas/rebalance/settlement.go) · [独立来源复核](../../../../internal/saas/rebalance/archive.go) · [来源反例](../../../../internal/saas/rebalance/archive_test.go)
- [委托约束协议](../../../../internal/protocol/batch_limit.go) · [Agent 限价检查](../../../../internal/agent/exchange/batch_guard.go)
