# J01 正式只读组合检阅

自北京时间 2026-12-25 用户直接指定，默认检阅为 Z8.J01-vote-style25@0.1.0。只读、禁止委托、禁止自动晋级。登记为 USER_DESIGNATED_OFFICIAL_READ_ONLY，validation.qualified=false。采用主成本与实际统一账户。Z3.73-20 保留为上游及对照，明确要求检阅 Z3 时仍用原登记。独立 JF01 不从实仓接管，禁止把该账本的虚拟库存带入本流程。

## 操作顺序

在 H:\Quant 下执行。各次 PowerShell 会话先设置兼容环境。

```powershell
$env:PYTHONPATH=Join-Path $env:USERPROFILE 'AppData/Local/Temp/quantsaas-z2-python-numpy126'
$env:PYTHONIOENCODING='utf-8'
python -B -m tools.soxs_template.z3_execution_v18 verify
python -B -m tools.soxs_template.z3_official
python -B -m tools.soxs_template.z3_shadow84
python -B -m tools.soxs_template.z3_decision_clock verify
python -B -m tools.soxs_template.z8_j01_official verify
```

先核对 research_champions 下 active_portfolio_review.json 与四份 active_z3 登记。Z3 若缺最新共同收盘，按 [V18 手册](z3-execution-v18.md) 和 [Z3 影子手册](z3-shadow84.md) 用真实双成本输入补齐 Z3 时钟账本，再核 J01。纽约收盘与当日加密 UTC 20:00 日切均完成才产生信号。12 月 24 日是已核验的首个 J01 参考状态，仅衔接权重，不能追补报价。12 月 28 日起按新共同收盘推进。无新收盘只作持仓、成交和到期复核，不重复登记。

## 实仓输入与连续状态

- 当日最新的 z3-dual-inputs_北京时间日期 目录应含 main、stress、prices、hype 的 JSON 和对应 JM8 权重快照。不得用历史日期硬编码脚本冒充新数据。
- 执行 `python -B -m tools.soxs_template.z8_j01_snapshot`，只读查询统一账户、持仓及 13 个品种的普通和条件单。只输出本地快照路径。另按原检阅要求复核终态、逐笔成交、V7 退出和订单身份。快照不是成交对账证明，禁止提交真实委托。
- 使用刚核对的快照。若 verify 显示 complete=false 且 next_close 与 latest 相同，执行 `python -B -m tools.soxs_template.z8_j01_official append <快照路径>`。只接受新鲜、与决策日对齐的输入，按前一收据连续推进。再运行 `python -B -m tools.soxs_template.z8_j01_official targets` 读取正式相邻目标。拒绝跳日和过期输入。无凭证、校验失败、持仓归属存疑或条件单未解时明确报告并停止新增，不能改登记、重开、补造或退回 Z3。收据在本机 private/j01/official-v1。不要提交任何私有文件到 GitHub。
- current.core 是按统一权益计算的有符号权重，顺序 BTC、ETH、SOL、HYPE、SOXS、SOXL、SPY。current.third 依次对应 LLY、GLD、SLV、BNO、SPCX、ANT 的信号，执行对照为 LLYUSDT、XAUUSDT、XAGUSDT、BZUSDT、SPCXUSDT、ANTUSDT。先核合约身份、单位、标记和步长，代理与合约价格不得混用。reserve 已含第三仓占用，core 已扣预留并应用增强，禁止再次乘份额或倍率。
- 第三仓以 195 原规则及已核库存更新。旧仓未卖不释放资金，新增在途按不利名义计入风险，不当成已成交。最多三项。review_pending 为真、挂单冲突或未确认旧仓释放时，不给无条件新增。第三仓以次日开盘为研究执行代理，缺少原生限定价规则时只列目标、缺口与待核说明。任何实际操作均须另行授权。

## 报价与报告

按目标权益除标记价得到数量，减实仓和方向明确的在途余量，按合约步长向零截断。反向单、过期未撤单和未确认条件单单列，禁止重复计入。减仓不可超过实仓。每笔列已成数量、累计成交 U、剩余量及按当前限价估算的剩余 U。批次去重。所有订单和成交资料只在本机处理。

J01 的双核心私有请求存于 data/local/soxs_template/private/j01/，填写经过独立对账的 day、account_ms、reconciled=true、conflicts_checked=true 和 orders 数组。逐笔含 symbol、side、quantity、position_quantity（实际带符号数量）、reduce_only、signal_date。只允许已核实净差额，未核实不填 true。执行 `python -B -m tools.soxs_template.z8_j01_official plan <请求路径>`。同一净数量和同一盘口并列 j01、v18、original、shadow 及各自名义金额，先展示 J01。345 对已有仓主动加仓与清仓的首挂，在 V18 价格上向同侧盘口靠近剩余距离 75%，按完整跳数向原价取整。其余情况沿用 V18。缺失盘口不出可执行价。V7 原阶梯及其他条件不变。盘前标示预估，当日 08:00 首挂，错过不补挂。开盘仅核对已确认原单余量，按原锚偏离 0.50% 和 V18 规则核对，不再叠加 75%。加密次日 08:00 到期，不跨周末续挂。不得自动撤改。J01 报价单独存档，不将其登记为 Z3 报价。

Z3 基准仅按自己的目标单独对比。保留 z3_decision_clock plan 以及原有 V18 和 84 观察，按其自身委托身份核对。不得把两个版本的净差额合并。JM8、晴雨预警、分账、周线、执行回执等原检阅项目继续保留。日常任务为只读，任何真实交易必须由用户另行明确授权。

## 证据与限制

验证用 `python -B -m tools.soxs_template.test_z8_j01_official`，独立前瞻状态用 `python -B -m tools.soxs_template.z8_jf_forward status`。J01 历史 126 期胜率、前三正贡献集中度和原大增量条件未全部通过。J01 不自动获得实盘执行权限。旧 active_z3.json 仍指向 Z3，不能用其覆盖组合层默认指针。
