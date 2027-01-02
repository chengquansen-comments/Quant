# QuantSaaS 组合调仓开发循环

当前入口为[跨阶段开发与验收](live/cross-stage/README.md)。非交易开发与实盘证据分别检查。开发进度不会因等待真实授权或成交而停在第一关。

**当前总目标**见[实盘开发循环与八项原则](live/README.md)。平台每天自动检阅，用户逐批确认后执行实盘，平台自动跟踪、处理到期和对账。只有新入口 `./scripts/check-portfolio-live.ps1 -Action final` 可以判定实盘闭环。开发验收不改变交易权限。

最新进度见 [S05–S06 验收及安装说明](s06.md)。在[前十轮](ten-loops.md)基础上完成跨仓回收、隔离安装和单一写入方恢复。开发验收 10/10，系统场景 16/16，均限隔离模拟。正式检阅和实盘未切换。

[模拟版源码包](release/paper-source.zip) · [校验摘要](release/paper-source.sha256) · [安装器](../../scripts/portfolio_loop/install.py) · [逐项证据](evidence/s06.json)

原 S06 成功标准继续作为隔离模拟基线。关闭 Codex 对话后，平台能独立完成仓位检阅、人工确认、模拟委托、到期核销和逐笔对账。真实委托、自动交易和资金划拨不在本次授权范围。任何一轮通过都不改变实盘权限。

[验收清单](success-criteria.json) · [本轮验收结果](evidence/latest.json) · [任务队列](task-queue.json) · [首轮失败与修复](evidence/iterations.md) · [第一项系统工作](S01.md)

合成账户浏览器验收见[桌面确认界面](evidence/desktop.png)和[手机刷新结果](evidence/mobile.png)。示例价格、持仓及方向只用于前后端联调。

## 两层结论

- D01–D10 判断本机开发版本是否可继续。六项业务规则、原生核验、Maker 和到期规则、浏览器联调及全量工程回归都要通过。只有 full 或 watch 的完整运行可以判定。
- S01–S06 判断平台是否能独立工作。16 个指定的系统场景必须实际运行并通过。没有对应场景的项目标为待验，测试被跳过或执行失败标为失败。创建模拟批次、刷新页面、复用真实订单回报或使用旧版人工脚本均不能充当独立的模拟订单生命周期。
- 开发退出码为零只表示相应检查集通过。模拟判断使用 system。模拟验收不要求真实交易，实盘启用和逐批授权独立核实。

## 每轮开发方式

1. 在主工作区执行 next，按失败优先、再按待验顺序选择第一项。先核实它与当前三份设计文档及用户约束一致。出现新的策略版本或证据版本时先复核目标，不得改写旧验收记录。
2. 为这一项写一个实际会失败的行为测试。先复现实例，再做最小实现。测试要核对可观察的输出、副作用和重启后的持久状态。对接新系统用例时，函数名须与清单一致，使用隔离账户、可控时钟和本地模拟 Agent。不得写空测试、以存在文件代替行为、删除失败项或调宽预期。
3. 先定向跑测试，再运行 dev。失败回到同一项，留下失败原因和修复证据。改到策略或历史适配时保持同一 Step，保留失败历史，独立复核两档成本。触及交易权限不自动开放。
4. 运行 full。对同版本、同代码复验，核对 status、system 和下一任务。遇到同一问题重复失败，应先检查依赖与方案，不做无变化的空重试。若证据缺失，独立推进下一项可做的准备，缺项仍保留。
5. 原系统检查通过时结束模拟范围，继续按[实盘独立判据](live/criteria.json)核验后续阶段。提交经审查的变更和脱敏结果。原始日志、临时数据库、账号、凭据和实盘收据留在本机。已有策略实例、定时检阅、实盘门禁与历史账本不得由循环变更。

## 运行

在 H:/Quant 的 PowerShell 中运行。首次准备隔离浏览器依赖使用 `npm ci --prefix scripts/portfolio_loop --ignore-scripts`。前端复用已安装的项目依赖。本机需要 Chrome、Edge 或 Chromium，可用 PORTFOLIO_BROWSER 指定本地可执行文件。合成测试使用独立浏览器上下文、随机回环端口和临时 SQLite，不启动生产服务。

| 命令 | 作用 |
|---|---|
| `./scripts/check-portfolio-loop.ps1 -Action next` | 读取最新有效结果，给出下一项及验收要求 |
| `./scripts/check-portfolio-loop.ps1 -Action dev` | 定向 Go、Python、本地原生服务、历史证据、前端和隔离浏览器 |
| `./scripts/check-portfolio-loop.ps1 -Action full` | 先跑定向检查，前序通过后顺序执行 go list 与全量 go test |
| `./scripts/check-portfolio-loop.ps1 -Action status` | 分别报告开发和系统各项状态 |
| `./scripts/check-portfolio-loop.ps1 -Action system` | 只核对已生成证据，最终成功返回 0，缺项或失效返回 2 |
| `./scripts/check-portfolio-loop.ps1 -Action watch -Minutes 30` | 前台监听，首次全检，受检文件变化后重新全检。达到系统标准或监听期限即停止，不中断正在运行的检查 |

watch 只负责检查和排队，代码修改由开发者或当前获授权的 Codex 会话完成。没有安装常驻进程、后台改码或实盘任务。锁和资源检查保护共用电脑。每轮在 `data/local/portfolio-development/<UTC 时间>/` 新建目录，不覆盖旧记录。未完成的运行保留 progress.json。最新有效结果和待办写入上级目录的 latest.json 和 queue.json。源文件或验收清单变化后，旧结果不再代表当前版本。

## 项目入口

- [PowerShell 入口](../../scripts/check-portfolio-loop.ps1) · [执行与排队](../../scripts/portfolio_loop/run.py) · [验收器自测](../../scripts/portfolio_loop/test_runner.py) · [证据复核](../../scripts/portfolio_loop/evidence.py)
- [浏览器脚本](../../scripts/portfolio_loop/browser.mjs) · [隔离服务](../../scripts/portfolio_loop/loopback_test.go.txt) · [界面入口](../../web-frontend/tests/portfolio-loop.html) · [前端测试依赖](../../scripts/portfolio_loop/package.json) · [锁定版本](../../scripts/portfolio_loop/package-lock.json)
- [资金与压力修复](../../internal/quant/positionbasis/review_risk.go) · [风险回归用例](../../internal/quant/positionbasis/loop_acceptance_test.go) · [模拟批次隔离用例](../../internal/saas/api/handler_portfolio_review_test.go)
- [工作台前后端说明](../../reports/z8/portfolio-workbench-v2/README.md) · [原实施计划](../../reports/z8/ms275e-quantsaas-implementation-20270102.md)

工作区开发循环和独立演示包分开验收。研究工具及封存数据仅用于工作区复核，独立安装采用受控源码清单和固定合成样例。研究结果与平台运行能力分开评价，均不推导实盘收益或授权。
