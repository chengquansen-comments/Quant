# 多尺度周期与资产定价研究

**2026-12-14 研究快照**　完成 R01–R17。正式信号 0，应用候选 0。研究使用本地冻结历史，独立前瞻 0。仅持久化派生证据、研究说明和代码。未改历史策略、生产服务、采集或订单。

[恢复状态与队列](state.json) · [继承审计](audit.md) · [机制与因子库](mechanisms.md) · [逐项实验账本](ledger.json) · [反证库](knowledge/) · [研究卡与应用状态](application.json)

## 三个直接影响后续研究的发现

1. **做空 SOXS 要直接测盘中损失。** 在真实拆股日线的 2,514 个重叠五日窗口，按 5% 年化借券与 3.6bp 回补费，初始单位空头损失触及 15% 的窗口为 532 个。若以 SOXX 同期收盘跌 5% 代替，会漏掉 162 个，另错计 5 个。仅用 SOXS 收盘也漏掉 150 个。五个分离相位各漏 27.78%–33.33%。这是风险口径比较，不能解读为提前量、成交损失或原账户表现。[核算与敏感性](r06/labels.json)
2. **对照强弱随时期变化。** 在近期三组历史复核里，单一不利方向波动率 Down 比五变量模型 B 的 Brier 低 1.67%–1.97%。但早期 SOXX 复核反向。2026 年至 10 月 14 日，Down 对 SOXX 平均报 18.84%，触及事件的原点占 28.43%。五个分离相位都低估。继续保留两个对手，不把较低的平均误差等同于概率可靠。[逐年误差](r09/attribution.csv) · [校准](r17/calibration.csv)
3. **宏观版本的选择会改变方向。** NFCI 四周变化在同一首发日重建与最终归档之间有 97/520 周严格反号。共同版本相对首版拼接能降低 SOXX 误差，但仍不如 B。HY 与 IG 同源首版历史较短，另一份长 HY 档仅能作代理。WSTS 的 486 个月回补资料只有四个历史存档时点。[版本](r11/vintages.csv) · [信用](r13/coverage.json) · [销售](r15/wsts.csv)

## 确认性历史复核与归档卡

改善为 1−候选 Brier/B 的 Brier，正值更好。每一项都在对应测试前提交规则。R04 与 R08 来自 25 项探索中的 3 个初筛入围项，R10 单独检验事后发现的基线排序。调整后 p 按各冻结检验族计算，不能解释为全项目搜索校正。

|研究卡|原点 / 分离标签|相对 B|调整后 p|决定|
|---|---:|---:|---:|---|
|[SOXX 五日振幅](cards/RANGE5-SOXX.md)|699 / 140|+0.883%|0.578|拒绝，未达 1%，依赖 2025 年|
|[SMH 五日振幅](cards/RANGE5-SMH.md)|699 / 140|−0.164%|0.578|拒绝，邻域同样不稳|
|[SOXS 冲高回落](cards/SOXS-EXCURSION.md)|949 / 190|−0.384%|1.000|拒绝，成本情景均负|
|[SOXX 下行波动迁移](cards/SOXX-DOWN30.md)|3,213 / 643|−0.154%|1.000|拒绝，早期 13 年仅 4 年正|

所有复核采用同一执行上下文的独立代码自审。第二实现用逐行标签、SciPy BFGS 和显式重抽区块检查主模型，共 5,560 条标签，预测概率偏差最大低于 6×10⁻⁹。没有第三方背书。相关 ETF 和重叠窗口不能当作独立观察。

## 每轮证据

|轮次|问题及结果|
|---|---|
|[01](r01/scores.csv) · [02](r02/scores.csv)|加密、利率、美元、股债相关、产业产出与金融条件。资金费率平均改善 3.14%，去最佳年后 −0.23%|
|[03](r03/scores.csv) · [04](r04/results.json)|振幅通过初筛后按[冻结规则](freeze04.md)复核失败|
|[05](r05/scores.csv)|Z2 1.3.0 原生篮子 1,921 日。三项均失败，BTC 相对方向去最佳年反向。[组成与换篮](design05.md)|
|[06](r06/labels.json) · [07](r07/scores.csv) · [08](r08/results.json)|真实 SOXS 标签、直接风险快筛与[确认规则](freeze08.md)|
|[09](r09/attribution.csv) · [10](r10/results.json)|基线归因及[不重叠早期迁移](freeze10.md)|
|[11](r11/vintages.csv) · [12](r12/scores.csv)|NFCI 首版、同版和末版的区别。禁止末版进入预测|
|[13](r13/coverage.json) · [14](r14/scores.csv) · [15](r15/wsts.csv)|长 HY 归档、信用与趋势背离均未过筛，WSTS 历史时点不足|
|[16](r16/state.md) · [17](r17/calibration.csv)|EBP 发布版本未核实，分离相位校准诊断|

## 复算

在本目录运行，需完整 Git 历史及本机原始研究档案。历史数据和交易资料不上传。采集快照变化会触发哈希拒绝，换源必须另建版本。主栈 Python 3.11、NumPy 2.4.6、pandas 3.0.6、DuckDB 1.5.6，复核另用 SciPy 1.17.1。裸仓库可用 Hub 的 jsonschema 环境做账本校验。basket_extract 需本机原生 Z2/JM8 及对应缓存，只离线运行。

```powershell
$repo = 'H:/Quant'
$local = "$repo/data/local"
$calc = "$local/data_center/.venv/Scripts/python.exe"
$old = "$local/ai_all_weather/market/raw/SOXX.json.gz"
$env:OPENBLAS_NUM_THREADS = '1'
$env:PYTHONUTF8 = '1'
& $calc extract.py "$local/data_center"
& $calc screen.py
& $calc macro.py
& $calc ranges.py "$local/data_center"
& $calc confirm.py
& $calc -B basket_extract.py $repo
& $calc basket.py
& $calc soxs.py "$local/data_center"
& $calc direct.py
& $calc validate_short.py
& $calc diagnostic.py
& $calc transfer.py $old
& $calc common.py
& $calc archive.py $local
& $calc calibration.py
& $calc catalog.py
$env:PYTHONPATH = "$local/ai_all_weather/.deps"
python review.py
python review_short.py
python review_transfer.py $old
python verify.py
```

每轮 rNN/state.md 记录当时结论和下一步，最新状态优先。首次筛选和对照定义见 [audit](audit.md)。源文件中 BTC20USDT、Z2ALTUSDT、RATIOUSDT 为内部序列名，分别指 UTC 20 时 BTC、冻结篮子和二者比值。记录级原点、模型预测和本地数据仅放在忽略的 .local 目录。本项目没有定时器、唤醒、外部消息或生产入口。
