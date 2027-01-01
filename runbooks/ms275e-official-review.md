# MS275E 正式只读检阅

北京时间 2027-01-02，用户指定 `Z8.MS275E@0.1.0` 接替 MS185EM。手动和每日 05:20 都按[正式选择](official-portfolio-review.json)解析。在 [统一检阅手册](official-portfolio-review.md)指定的工作目录和 Python 环境运行。

```powershell
python -B -m tools.soxs_template.z8_official_review verify
python -B -m tools.soxs_template.z8_ms275e_official verify
```

核对外层策略标识、主成本、原倍率 1.075、独立登记和手册摘要。日级决策时钟沿用 `z3-after-crypto@1.0.0`，取纽约共同收盘与同日 UTC 20:00 的较晚时刻，休市不新增决策。先核对 asof、upstream、recorded 和 receipts_current。只有共同日及本版凭证齐全才可能报告当前目标。校验失败即停止，无旧版回退。

## 接管前的检阅

本次仅变更正式选择，没有授权首次接管。独立账本尚未建立时，例行检阅报告最新共同日、上游覆盖、账户核对情况和缺项。状态 independent_inputs_missing 表示缺本版独立前态，upstream_missing 表示最新共同收盘信号未齐。缺失数值标待核。不得由旧目标、持仓、研究末日或假设空仓倒推策略资格。targets 和 append 在此阶段拒绝执行。

实际进行只读仓位检阅时，使用统一双核心在途核对程序及 MS275E 独立命名空间。下列操作只在本机执行。检查用刚采集的完整路径，公开材料中不得包含账户、订单、收据或密钥。

```powershell
$snapshot = python -B -m tools.soxs_template.z8_ms275e_official capture
if ($LASTEXITCODE -ne 0) { throw '采集未通过' }
python -B -m tools.soxs_template.z8_ms275e_official check $snapshot
```

采集和检查分别核验正式选择，绑定登记摘要、共同日、快照和相邻对账区间。快照只证明已核对的事实。保留原有真实义务及第三仓新开限制，待月检复评。不得自动接管、交易、改撤或划拨。

## 独立接管的前提

首次接管须用户另行授权。授权后单独建立并验证 MS275E 接管与连续记账入口，核对本版独立前态、253 个共同收盘的双核调拨前净值、63 期申请、五期已成交释放与抵扣、趋势与审批状态、卖出步速、第三仓预留和主动回收。实际仓龄、成本、未平旧仓、在途和成交按方向独立核对。旧版收据仅供旧版复核。正式选择本身不产生接管状态。

## 研究依据

沿用 [MS275E 规则](../docs/策略数学引擎.md) 和 [冻结回放核验](../tools/soxs_template/z8_ms275e_proof.py)。本机可运行 `python -B -m tools.soxs_template.z8_ms275e_official replay` 重验。历史 75,000 U 固定执行规模仅供复验。研究全窗 2021-05-03 至 2026-12-10，实际执行段从 2021-10-06 开始。正常路径核对 03-signals 与 06-pressure，单期延迟使用修订的 06b-pressure。原验收 32 项通过、29 项未通过、19 项证据不足，实际执行段累计家族八分块 PBO 为 32.86%。本次指定保留未通过结论。
