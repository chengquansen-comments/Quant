# MS275E 实仓接管和每日目标

自原生接入起，沿用下述只读入口，须先按[原生组合复核手册](ms275e-native-replay.md)构建本机 SaaS 计算进程。旧收据保留原签名与原算法验算，并由同一 Go Step 复核。接管后新共同收盘的授权续账使用原生结果并做旧核对照。缺程序、缺输入或结果不符时停止，不得退回纯 Python 出单或重新接管。

用户于北京时间 2027-01-02 单独批准实仓接管与目标计算。使用 `Z8.MS275E-takeover@0.1.0` 独立账本。首个共同日为纽约 2026-12-31，禁止再次接管。原 [MS275E 登记手册](ms275e-official-review.md) 及其原登记只反映晋升当时的状态，实仓读取按本手册处理。历史验收 32 项通过、29 项未通过、19 项证据不足。

## 检阅流程

按[统一检阅手册](official-portfolio-review.md)进入 H:/Quant、配置 Python 及核验最新共同收盘。按[实仓接管规则](../docs/策略数学引擎.md)核对独立输入。首次保留真实仓龄、成本与现有 SOXS 在途负担，未成交余量在净差额中扣一次。旧单没有本版策略许可或资金释放权。新分支浮盈峰值从接管时的已知正浮盈开始，第三仓等月检复评，不自动建仓。

1. [统一核验](../tools/soxs_template/z8_official_review.py)运行 `python -B -m tools.soxs_template.z8_official_review verify`。若不是 MS275E，按所选版本手册办理。下述命令均在相同环境执行。上游未核实或时钟不匹配时不报目标。
2. 新的相邻共同日先复核本版行情。使用[独立行情与实际仓龄](../tools/soxs_template/z8_ms275e_inputs.py)及[连续申请与投票](../tools/soxs_template/z8_ms275e_signals.py)。存量日复核已存文件即可。

```powershell
python -B -m tools.soxs_template.z8_ms275e_inputs facts
python -B -m tools.soxs_template.z8_ms275e_inputs semi
python -B -m tools.soxs_template.z8_ms275e_signals
```

3. [账户成本与规格](../tools/soxs_template/z8_ms275e_cost.py)仅使用交易所只读查询。保存本版独立快照、账户活动和实际风险仓龄。任一失败，停止出目标。

```powershell
$path = python -B -m tools.soxs_template.z8_ms275e_official capture
python -B -m tools.soxs_template.z8_ms275e_official check $path
python -B -m tools.soxs_template.z8_ms275e_inputs age $path
python -B -m tools.soxs_template.z8_ms275e_cost $path
```

4. [接管分支](../tools/soxs_template/z8_ms275e_handoff.py)仅在尚未记账且与上一日相邻的新共同日运行 `python -B -m tools.soxs_template.z8_ms275e_handoff append $path`。本地 takeover-v1 账本只追加。不得重用旧策略前态，不调用原版 append 或 targets。若前期在途冲突、存在第三仓旧仓、未核实的额外资金变动、未覆盖的半导体资金事件或跨期缺口，保留现有义务并专项核验，禁止填零。
5. 重验分支与统一入口后，按最新权益、实仓和可核实的未成交义务算净量。使用[只读价格预览](../tools/soxs_template/z8_ms275e_preview.py)查价。价格或规格无法核实时标待核，禁止追单和自动改撤。

```powershell
python -B -m tools.soxs_template.z8_ms275e_handoff verify
python -B -m tools.soxs_template.z8_official_review verify
python -B -m tools.soxs_template.z8_ms275e_handoff net $path
python -B -m tools.soxs_template.z8_ms275e_preview $path
```

直接报告实仓、未成交、目标、净差额、价格和预计金额。加密单预览按当日挂出估算次日北京时间 08:00 到期。执行后按币安订单的创建时间重算，每天 08:00 只处理昨天挂出的本批加密单，创建时间待核时保留。参见[统一检阅手册](official-portfolio-review.md)。成交额、现有挂单和新差额分开。只读检阅禁止下单、改单、撤单或划拨。[专项测试](../tools/soxs_template/test_z8_ms275e_handoff.py)使用合成输入，运行 `python -B -m unittest tools.soxs_template.test_z8_ms275e_handoff tools.soxs_template.test_z8_ms275e_official tools.soxs_template.test_z8_official_review`。

本增量依赖本机冻结的原始研究、登记、共用计算和受保护的账户接口。账户、订单、成本、成交凭证和实仓目标不随代码发布。
