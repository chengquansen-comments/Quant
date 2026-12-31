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

## 调仓计划

仅在独立前态、真实账户衔接、资金审批、双核心和第三仓规则都核实并获准后，使用本机正式手册规定的对应入口。缺本版完整收据时，报告实仓、在途、可验证的信号与缺口，禁止用模拟权益、历史策略或实仓倒推目标。没有新共同收盘时不重复入账。已有审批仍须复核最新实仓和在途，过时首挂不补挂。明确用户暂缓 BZ 的决定，下一次月检后重新评估，交易仍须单独确认。
