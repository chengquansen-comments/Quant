# Z8.JF01 · 195＋第三仓351＋加密355 的独立检验

[中文交互报告，下载后打开](data/local/soxs_template/backtest_catalog/z8-jholdout_20261225/J-forward.html) · [研究状态](data/local/soxs_template/research/z8-jholdout_20261225/state.json) · [封存的前瞻协议](data/local/soxs_template/research/z8-jforward_20261225/plan.json) · [前轮抗过拟合审计](Z8-robust.md)

[组合统计](data/local/soxs_template/research/z8-jholdout_20261225/metrics.csv) · [等敞口与窗口](data/local/soxs_template/research/z8-jholdout_20261225/portability.csv) · [逐段归因](data/local/soxs_template/research/z8-jholdout_20261225/events_j01.csv) · [早期对照](data/local/soxs_template/research/z8-jearly-r3_20261225/early.csv)

# J01 能否跨资产保留收益优势

## 四项同换的组合结果

|策略|年化 主 / 压|逐日最大回撤 主 / 压|
|---|---:|---:|
|195＋355|245.60% / 214.75%|23.36% / 24.74%|
|J01|260.97% / 229.27%|23.04% / 24.45%|
|J10|260.33% / 228.40%|23.50% / 24.91%|
|J11|258.83% / 227.09%|23.80% / 25.34%|

## 结论与限制

原组合在 2021-10-06 至 2026-12-10 依同一账本复现。10 万 USDT 起步，复利，主压单边成本 10 / 30 基点。只替换第三仓的四个长历史代理，LLY、GLD、SLV、BNO 依次对应 VHT、PHYS、GLTR、USL。其余两项与加密、V7 核心不变。先逐项再同时替换，六组篮子共享一段历史。

J01 在五种替换下对 195＋355 的年化与逐日最大回撤均改善，两档成本同平均敞口下终值与共同收盘 Calmar 也都更高。四项同换后，同敞口终值优势为 8.13% / 8.99%。主成本 126 期正倒排同时过线的只有 1/5。J10、J11 两档同敞口直接挑战 J01 均为 0/5。两者保留作库存保护和分配方式的对照。

六组双成本共十二条 J01 增量路径的最大贡献均来自 2025-08-13 至 2025-11-26。四项同换后，主成本该段相对对照的对数收益差为 +6.24 个百分点，V7 贡献 +6.62，加密 −0.32，第三仓 −0.07。按日将三仓净损益除以期初权益，再按 log(1+r)/r 分配并求差。分项舍入可能造成差异。第三仓替换无法独立验证这段 V7 收益。

四项同换后前三段占正贡献 62.20% / 60.50%，仍超 60%。扣除前三段对数贡献，剩余相对终值为 +6.39% / +7.31%。这里保留实际路径状态，未撤销交易重跑。前轮同族八块 PBO 52.86% 仍超过 20%。新检验没有消除旧失败，也未重新授予 DSR、邻域、延迟、原生成交或独立样本外通过资格。

早期仅测第三仓。2015-01-02 至 2021-10-05，固定最高 50% 新目标，旧仓漂移和未退出库存继续占用。195 对照 169 使用相同选择框架，169 不加 195 的过热暂停。六组双成本下 195 年化全部较低。仅换 VHT 时回撤也更深。原篮子与四项同换的 195 主成本均有六个盈利年度片段，2021 只计至 10 月 5 日。完整双核心的 252 日预热和分钟执行数据无法延伸至该早期区间。

DGL 日线接口返回 404，在读取策略结果前改用 PHYS 并重新冻结。早期单测两次因旧仓漂移断言及 169 接口不兼容中止，保留三份失败记录。代理按可用历史选择，存在幸存者偏差。资产迁移、逐年、分组贡献与匹配均为历史检验，未新增独立行情。

Z8.JF01 已于 2026-12-25 冻结，初始前瞻记录 0。纽约 12 月 24 日仅预热。12 月 28 日起每个共同收盘开出四组双成本目标，首日空库存不记收益。按纽约常规收盘与 UTC 20:00 的较晚者决定，次日北京时间 08:00 前封存。加密分钟量与资金费模拟，V7 用日净损益，第三仓按次日开盘代理。库存取已模拟成交量。若上游缺失或超时，保留缺口，禁止追填。

每 126 个收益日核查一次，252 日复核完整窗口，1008 个收益日为本批终点。届时仍须通过同敞口、延迟、事件撤销和全族门槛。继续观察 J01、J10、J11，暂停同窗调参。正式 Z3、V18 和交易权限不变。

## 配置与版本

- Z8.355-style-fast-center25-X1@0.1.0
- Z8.J01-vote-style25-X1@0.1.0
- Z8.J10-vote-guard-15-X1@0.1.0
- Z8.J11-equal-guard-15-X1@0.1.0
- Z8.JX-195@0.1.0
- Z8.JX-169@0.1.0
- Z8.355-style-fast-center25-F01@0.1.0
- Z8.J01-vote-style25-F01@0.1.0
- Z8.J10-vote-guard-15-F01@0.1.0
- Z8.J11-equal-guard-15-F01@0.1.0

## 运行

在具备上游冻结输入及原中止记录的工作区，依次运行 python -B -m tools.soxs_template.模块名，模块为 z8_jf_inputs_r2、z8_jf_transfer、z8_jf_early_r3、z8_jf_report。冻结源数据须保持原路径与摘要。保留原中止协议供追溯。前瞻已登记，仅用 z8_jf_forward status、capture、check，禁止重新起算。

## 可复核范围

在本目录运行 [python -B verify_forward.py](verify_forward.py) 可用 NumPy 独立核对 72 条净值路径、分腿守恒、156 项归因、绑定摘要及前瞻协议。[清单](manifest.json) 包含历史版本。校验时保留 Git 原始字节，避免自动换行转换。完整行情重建依赖原工作区行情缓存及上游工具。原始供应商行情、本地任务和账户资料未打包。登记日尚无独立收益日。

## 交付文件

- [data/local/soxs_template/backtest_catalog/z8-jearly-r2_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jearly-r2_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jearly-r3_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jearly-r3_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jearly_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jearly_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jholdout-input-r2_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jholdout-input-r2_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jholdout-input_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jholdout-input_20261225/backtest_record.json)
- [data/local/soxs_template/backtest_catalog/z8-jholdout_20261225/J-forward.binding.json](data/local/soxs_template/backtest_catalog/z8-jholdout_20261225/J-forward.binding.json)
- [data/local/soxs_template/backtest_catalog/z8-jholdout_20261225/J-forward.html](data/local/soxs_template/backtest_catalog/z8-jholdout_20261225/J-forward.html)
- [data/local/soxs_template/backtest_catalog/z8-jholdout_20261225/backtest_record.json](data/local/soxs_template/backtest_catalog/z8-jholdout_20261225/backtest_record.json)
- [data/local/soxs_template/research/z8-jearly-r2_20261225/failed_run.json](data/local/soxs_template/research/z8-jearly-r2_20261225/failed_run.json)
- [data/local/soxs_template/research/z8-jearly-r2_20261225/protocol.json](data/local/soxs_template/research/z8-jearly-r2_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jearly-r3_20261225/early.csv](data/local/soxs_template/research/z8-jearly-r3_20261225/early.csv)
- [data/local/soxs_template/research/z8-jearly-r3_20261225/paths.npz](data/local/soxs_template/research/z8-jearly-r3_20261225/paths.npz)
- [data/local/soxs_template/research/z8-jearly-r3_20261225/protocol.json](data/local/soxs_template/research/z8-jearly-r3_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jearly-r3_20261225/results.json](data/local/soxs_template/research/z8-jearly-r3_20261225/results.json)
- [data/local/soxs_template/research/z8-jearly_20261225/failed_run.json](data/local/soxs_template/research/z8-jearly_20261225/failed_run.json)
- [data/local/soxs_template/research/z8-jearly_20261225/protocol.json](data/local/soxs_template/research/z8-jearly_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jforward_20261225/plan.json](data/local/soxs_template/research/z8-jforward_20261225/plan.json)
- [data/local/soxs_template/research/z8-jholdout-input-r2_20261225/protocol.json](data/local/soxs_template/research/z8-jholdout-input-r2_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jholdout-input-r2_20261225/results.json](data/local/soxs_template/research/z8-jholdout-input-r2_20261225/results.json)
- [data/local/soxs_template/research/z8-jholdout-input-r2_20261225/sources.csv](data/local/soxs_template/research/z8-jholdout-input-r2_20261225/sources.csv)
- [data/local/soxs_template/research/z8-jholdout-input_20261225/failed_run.json](data/local/soxs_template/research/z8-jholdout-input_20261225/failed_run.json)
- [data/local/soxs_template/research/z8-jholdout-input_20261225/protocol.json](data/local/soxs_template/research/z8-jholdout-input_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jholdout_20261225/earlier_years.csv](data/local/soxs_template/research/z8-jholdout_20261225/earlier_years.csv)
- [data/local/soxs_template/research/z8-jholdout_20261225/events_j01.csv](data/local/soxs_template/research/z8-jholdout_20261225/events_j01.csv)
- [data/local/soxs_template/research/z8-jholdout_20261225/metrics.csv](data/local/soxs_template/research/z8-jholdout_20261225/metrics.csv)
- [data/local/soxs_template/research/z8-jholdout_20261225/paths.npz](data/local/soxs_template/research/z8-jholdout_20261225/paths.npz)
- [data/local/soxs_template/research/z8-jholdout_20261225/portability.csv](data/local/soxs_template/research/z8-jholdout_20261225/portability.csv)
- [data/local/soxs_template/research/z8-jholdout_20261225/protocol.json](data/local/soxs_template/research/z8-jholdout_20261225/protocol.json)
- [data/local/soxs_template/research/z8-jholdout_20261225/report.md](data/local/soxs_template/research/z8-jholdout_20261225/report.md)
- [data/local/soxs_template/research/z8-jholdout_20261225/results.json](data/local/soxs_template/research/z8-jholdout_20261225/results.json)
- [data/local/soxs_template/research/z8-jholdout_20261225/state.json](data/local/soxs_template/research/z8-jholdout_20261225/state.json)
- [tools/soxs_template/z8_jf_data.py](tools/soxs_template/z8_jf_data.py)
- [tools/soxs_template/z8_jf_early_r2.py](tools/soxs_template/z8_jf_early_r2.py)
- [tools/soxs_template/z8_jf_early_r3.py](tools/soxs_template/z8_jf_early_r3.py)
- [tools/soxs_template/z8_jf_forward.py](tools/soxs_template/z8_jf_forward.py)
- [tools/soxs_template/z8_jf_inputs.py](tools/soxs_template/z8_jf_inputs.py)
- [tools/soxs_template/z8_jf_inputs_r2.py](tools/soxs_template/z8_jf_inputs_r2.py)
- [tools/soxs_template/z8_jf_paper.py](tools/soxs_template/z8_jf_paper.py)
- [tools/soxs_template/z8_jf_report.py](tools/soxs_template/z8_jf_report.py)
- [tools/soxs_template/z8_jf_test.py](tools/soxs_template/z8_jf_test.py)
- [tools/soxs_template/z8_jf_transfer.py](tools/soxs_template/z8_jf_transfer.py)