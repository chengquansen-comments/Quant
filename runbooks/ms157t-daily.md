# MS157T 每日仓位检阅

每日北京时间 05:20 在原对话检阅，使用 `Z8.MS157T@0.1.0`，主成本，原倍率 1.075。只读，禁止自动交易、自动接管、补旧日及修改旧收据。时钟和独立输入以本机 runbooks/ms157t-official-review.md、runbooks/core-order-guard.md 和正式登记为准。

## 工作区增量

- [加密、双窗口增强投票和第三仓](../tools/soxs_template/z8_ms157t_market_facts.py)
- [半导体双短、方向、增强档和减速](../tools/soxs_template/z8_ms157t_market_review.py)
- [从真实成交重建风险仓龄](../tools/soxs_template/z8_ms157t_inventory_age.py)
- [合成测试](../tools/soxs_template/test_ms157t_inventory_age.py)

代码依赖已有的 MS157T 本机登记、原研究模块、市场输入和 NumPy 1.26 环境。此增量不包含账户材料、历史凭证或其他工作区中尚未发布的依赖。私有输入和收据留在本机。合约状态、持仓、已成交与在途必须分别核清。

## 检阅步骤

先按原时钟核验最新上游日期，在两地日线都完成后使用以下入口。半导体复算按前一个原始增强档决定当前档位，从原始市场数据重算两档成本，并核对已冻结的 1,301 行，不借用其他版本的策略目标或库存。月选诊断读取 84、105、126 期的四标的真实收盘价，并核实防守信号前缀。它只给出新的候选排名和各标的资格条件，不代替上一共同日的策略持有资格。

```powershell
python -B -m tools.soxs_template.z8_ms157t_official verify
python -B -m tools.soxs_template.z8_ms157t_market_facts
python -B -m tools.soxs_template.z8_ms157t_market_review
python -B -m tools.soxs_template.z8_ms157t_official capture
python -B -m tools.soxs_template.z8_ms157t_official check <本版快照>
python -B -m tools.soxs_template.z8_ms157t_inventory_age <本版快照>
```

新快照只能走 MS157T 专用入口。逐单核对当前周期终态、未平量和成交金额。仓龄仅计真实持仓从最近一次空仓至今经过的共同决策次数。减仓按比例保留风险仓龄，新增按数量加权。仓龄不能产生、延长或重建策略资格。出现方向反转、需分页、活动缺失或核对不符时阻断。

## 用户确认的首次接管分支

北京时间 2026-12-31 用户明确同意按真实账户新建 `Z8.MS157T-takeover@0.1.0`，每日实际检阅从该分支延续。正式原版校验只用来确认原倍率、时钟和证据。首次记录为纽约 2026-12-30，保留实际记录时间，未写入原版 official-v1。已成功接管后切勿再次 adopt。

- [接管及相邻日续账](../tools/soxs_template/z8_ms157t_handoff.py)
- [接管、独立性与跨月测试](../tools/soxs_template/test_z8_ms157t_handoff.py)

原版的独立收据仍可能为空，应和本分支状态分别披露。本分支的首期承接真实有符号持仓和逐笔风险仓龄。资格、增强、延期和追单从空起步，半导体原档来自独立行情重算。第一步扣留存仓位至多 12.5 点，不重置实际持仓年龄。保持第三仓 2.5 点缓冲，不新增实仓，下一月首个共同收盘重新评估，没有自动委托权。

先按上文核对最新上游与本版市场和账户。依次执行下列命令。仅在上一收据与最新交易日相邻且本版输入齐备时执行 append。若已有最新日收据，只需核实实仓、成交和当前缺口。

```powershell
python -B -m tools.soxs_template.z8_ms157t_handoff verify
python -B -m tools.soxs_template.z8_ms157t_handoff append <已核对的本版快照>
python -B -m tools.soxs_template.z8_ms157t_handoff net <已核对的本版快照>
```

必须使用本版专用 capture 和 check，逐笔核价、核实仓龄和在途。net 在本版快照及活动核验后逐腿调用双核心在途核对的 need，按用户实际权益折算；交易所规格变动须再查。跨日检查必须从上一期申请和原始增强档、三期回收记忆、资金预留、第三仓资格、延期恢复与 V7 净义务推进。若出现新的半导体资金事件、此前没有的工具许可、已持有或在途的第三仓、特殊订单或账目不一致，保留义务并专项复核，不得以零或旧申请代填。不得把收盘许可、净差额或本次接管同意视作交易授权。

## 原版调仓计划

仅在独立前态、真实账户衔接、资金审批、双核心和第三仓规则都核实并获准后，使用本机正式手册规定的对应入口。缺本版完整收据时，报告实仓、在途、可验证的信号与缺口，禁止用模拟权益、历史策略或实仓倒推目标。没有新共同收盘时不重复入账。已有审批仍须复核最新实仓和在途，过时首挂不补挂。明确用户暂缓 BZ 的决定，下一次月检后重新评估，交易仍须单独确认。
