# Z3.73-20 正式检阅、V18 报价与 Z3.84 影子对照

自 2026-12-20 起适用于组合检阅，包含原仓位检阅对话。仅限只读。自 2026-12-23 北京时间 08:10 起，[V18](z3-execution-v18.md) 是正式加密报价参考，原版为对照，Z3.84-risk-50@0.1.0 是正式影子候选，绝无委托权，不把两个数量相加。不允许通过定时任务提交、修改、撤销或重试订单。明确的旧 Z2 历史比较仍用 Z2 v1.3.0。

## 每次检阅

本机 Python 的系统 NumPy 与 PyArrow 二进制版本不兼容。每个 PowerShell 会话在执行 Python 前先使用已验证的项目依赖，命令为 `$env:PYTHONPATH=Join-Path $env:USERPROFILE 'AppData/Local/Temp/quantsaas-z2-python-numpy126'`。如果目录已失效，先恢复兼容的 NumPy 1.26 环境再检阅，不修改系统 Python。观察器也适用。

1. 在 H:\Quant 读取 AGENTS.md 和 data/local/soxs_template/research_champions 下 active_z3.json、active_z3_review_execution.json、active_z3_shadow.json、active_z2_review_execution.json。运行 `python -B -X utf8 -m tools.soxs_template.z3_official` 、`python -B -X utf8 -m tools.soxs_template.z3_shadow84` 和 `python -B -X utf8 -m tools.soxs_template.z3_execution_v18 verify`。核实纽约共同收盘、原始目标及前一共同收盘，正式用主成本。Z2 仅为底层及旧报价函数依赖，不得直接把 Z2 目标当成 Z3。原始预算0.4至1.6、每日最多变化5点，应用上限1.2，1.05倍基础放大、30%仓内趋势、保证金保护，无独立BTC空头。
2. 有新共同收盘时，按冻结模型连续重建加密和V7输入，检查日线时钟和可见性、双成本及历史前缀。参照 z3_dual_inputs.py 和 z3_dual_bridge.py 的流程扩展日期到新独立目录，原脚本的日期是历史日期，不能直接用于新会话。将真实输入包的 strategy 置为 Z3.73-20@0.1.0，previous、day、inputs 必须相邻、完整，调用 `python -B -X utf8 -m tools.soxs_template.z3_official append <包路径>` 后重验。数据不全就记录缺口，不补造、不沿用旧目标。没有新共同收盘时，不另创周末交易点。日线定点，小时仅辅助。
3. 运行 `python -B -X utf8 -m tools.soxs_template.z3_shadow84_watch settle` 及 `python -B -X utf8 -m tools.soxs_template.z3_shadow84_watch status`，再运行 `python -B -X utf8 -m tools.soxs_template.z3_execution_v18 status`。先按上次检阅时间核实统一账户权益、持仓、条件单、普通单、终态及成交、V7已退出和在途余量。按原规则区分已确认净委托、原生V7阶梯和条件意图，不重复计算。已成交数量与累计成交U按交易所回报，未成交量及金额按当前限价，未核实标待核。不得累计重复的交易所订单号。以当次统一账户权益核算，原模拟账户如展示须单列。
4. 生成本机私有请求 JSON，存于 data/local/soxs_template/private/z3-shadow84/ 下，核对真实账户后才填写 reconciled。day 为最近已完成纽约共同收盘日期，account_ms 为账户核对时的 Unix 毫秒。加密买入须另填已核实的 position_quantity。每标的一行，仅含本轮已核实的净差额；不含密钥。字段格式如下，示例不是真实建议。

```json
{"day":"YYYY-MM-DD","account_ms":0,"reconciled":true,"orders":[{"symbol":"ETHUSDT","side":"SELL","signal_date":"YYYY-MM-DD","quantity":"0.01","reduce_only":true}]}
```

5. 用 `python -B -X utf8 -m tools.soxs_template.z3_execution_v18 plan <请求路径>` 生成并留存 V18、原价及影子预览（内部调用原 plan，不重复登记）。signal_date 与 day 同日，另核对加密 UTC 20 日切和 V7 交易时段。账户核对不超过15分钟，过期先重查。未核对时不可编造空单。已确认无净差额可用空 orders。无新一轮时报告上次在途和到期时间，不补挂。首次启动失败或缺口须在检阅说明原因，保留原价能核对的部分。
6. 首屏表列标的、方向、开减、同一净数量、V18 正式限价与金额、原规则参考限价与金额、Z3.84 影子限价与金额、分级原因、盘口时间、首挂、改单与失效时间。v18 和 v18_usdt 为正式参考及名义金额，limit 为登记的原参考价，original 为盘口保护后的原报价，shadow 为影子。05:20 标明预估。开盘只对已核实的原始未成交余量给三套条件报价，按原0.50%偏离和当时的盘口复算，不能提前承诺开盘价格。V7 三列相同，每一档计划金额仍单列。影子不得作为真实追加委托。若未取得有效盘口，明确显示待核，给出比例和公式。
7. 相邻正式加密权重变化决定卖出分级，目标归零靠近50%，下降未归零靠近25%，其余0%。包括单币归零。价格靠近比例不是改变数量。以卖一为实时被动边界，在原受保护卖价与卖一间插值，向上取整。影子加仓及 V7 保持原版。正式加密买入按 V18 首建、主动加仓及漂移补仓分级。观察价不替代用户实际审核或下单规则。

## 执行观察与核销

- 定时观察器分别运行 `python -B -X utf8 -m tools.soxs_template.z3_shadow84_watch first` 和 `python -B -X utf8 -m tools.soxs_template.z3_shadow84_watch opening`。仅使用盘前已登记的计划，允许提前5分钟启动并在进程内等待目标时刻。取交易所时间及双边盘口，仅接受时点首分钟内不超过两秒的报价；失败即记缺口。无相应计划不采集。开盘条件快照不等于真实改单。若用户在非定时点查询，明确区分当时参考值和已封存快照。
- 在手动执行后或下次检阅，按已批准批次的交易所回执，核实所有原单和替换单身份。把映射写入私有文件，如 `{"YYYY-MM-DD/ETHUSDT":["原订单号","替换订单号"]}`，用 `python -B -X utf8 -m tools.soxs_template.z3_shadow84_watch link <映射路径>` 只读核对。键为信号日期/标的。仅限加密。禁止按相似价格猜测绑定；追加新号时保留旧号。回执未到或无单不记零成交。没有独立执行授权不下单。历史 Z2、V7 实单仍在检阅中单独核实。
- 到期至少一分钟后执行 settle 和 status。按同一计划初始数量，分别模拟 V18、原价与影子价的已成量、成交额、未成量，开盘基于各自模拟余量。V18 另用 z3_execution_v18 status 计算，开盘实际余量复核使用其 working 命令。核实实单累计成交、均价、余量和更新时间，实单及三种模拟分列。原始实单有延迟、撤改、数量不符或旧单超期都要单列标记，不混为同条件样本。无有效报价或挂单身份缺失均不声称成交差异。模型不含真实盘口队列。节假日不开盘不补挂；若到期前有有效开盘但缺报价且有模拟余量，则本次配对不完整。
- 私有日志使用不可覆盖的带摘要记录。本机目录 data/local/soxs_template/private/z3-shadow84/，不可推送实盘明细、订单号和用户资金。缺失采集单列。每次检阅汇报前一周期差额、缺口、累计配对数、风险单及未解决余量。
- Z3.91 的独立验证自登记后开始，只对整仓退出单独诊断。每个新危机按冻结协议归组，保留两期收益及全部非危机结果。历史失败项不得重置，影子成交不可当成实盘或样本外验收通过。常规 Z3.84 继续保留普通标准。
