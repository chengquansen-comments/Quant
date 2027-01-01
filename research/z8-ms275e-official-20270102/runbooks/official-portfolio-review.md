# 唯一正式策略与每日仓位检阅

北京时间 2027-01-02 用户指定 MS275E 接替 MS185EM。日常手动检阅与原对话每日 05:20 的定时检阅共用[唯一选择文件](official-portfolio-review.json)。新版本须经用户明确指定并独立登记。核对新登记和手册后整体替换选择文件，下一次运行自动跟随。研究排名、文件更新时间和输入是否齐全均不改变选择。

## 人工调仓立即执行

从北京时间 2027-01-01 起，用户明确要求执行调仓时，按[人工调仓时点](../AGENTS.md)和[策略时钟](../docs/策略数学引擎.md)立即复核并提交，另有指定时间则从其指定。08:00 只作模型参考。提交前复核最新正式收据、权益、实际持仓、在途和成交。每笔只在已批准的方向、数量和价格范围内处理尚缺的净量。优先采用建议限价，无法保持 Maker 时才按买一或卖一保护。原到期和余量规则保留，08:00 不重复提交。单独要求检阅、咨询或计划以及定时检阅均不启动交易。

## 检阅顺序

MS275E 现处于独立接管前。下文第三、四步只执行已具备条件的事实核对。未另行批准本版首次接管且完成独立衔接前，不生成收据或实仓目标。MS185EM 的接管账本只供历史核验，禁止作为本版前态。

在 H:/Quant 的同一个 PowerShell 进程中运行以下命令，保留 Python 断言。

```powershell
$env:PYTHONPATH=Join-Path $env:USERPROFILE 'AppData/Local/QuantSaaS/research/numpy126-jlv'
$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONIOENCODING='utf-8'
python -B -m tools.soxs_template.z8_official_review verify
```

1. [统一入口](../tools/soxs_template/z8_official_review.py)核对唯一指定版本、摘要、手册与权限，调用本版冻结程序的 verify。选择不一致即停止，不回退。外层 default_review 与 daily_review 表示当前用途。内层 verification 保留原登记时的状态，包括原来的 default_review=false。
2. 读取返回的 runbook。当前为 [MS275E 检阅手册](ms275e-official-review.md)。按纽约共同收盘与同日 UTC 20 点较晚者判断最新决策日。先核上游时钟，必要时按真实可见输入补全上游并重验。旧策略仅作上游信号来源或历史复核，禁止引入其账户状态、目标和审批。休市不新增决策。
3. 只使用本版入口的 capture 和 check 核对币安统一账户、真实风险仓龄、在途及逐笔成交。仅在全部独立输入已核实且确属相邻未记录收盘时，才按本版手册追加本版私有检阅收据并重验。禁止借用旧接管账本、重置、回填或生成假前态。首次接管需要独立授权。
4. receipts_current 表示当日收据齐备，不能单凭它生成委托。只有本版 targets 与本次实仓、权益、资金、在途及成交均核实，才输出目标、净差额与价格预览。缺件明确列出已核实事实与缺口，未核实金额标待核，空缺不当零。保留已有第三仓新开限制至月检复评。无下单、改撤、划拨或自动接管权限。
5. 旧 J01 的 active_portfolio_review.json、旧并列策略的 active_parallel_reviews.json 与旧接管手册保留供历史校验。JLR96 研究基准和 Z3.84 影子观察独立保留。账户、订单、凭据和收据只留在本机私有目录。

[检阅选择与收据测试](../tools/soxs_template/test_z8_official_review.py)通过 `python -B -m unittest tools.soxs_template.test_z8_official_review tools.soxs_template.test_z8_ms275e_official` 运行。此增量依赖工作区既有冻结策略程序、登记与本地研究数据。
