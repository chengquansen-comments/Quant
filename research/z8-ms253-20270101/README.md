# MS253–256 · 完整三仓成交回放

**MS253P 的原倍率年化是五项中最高的，主压为 457.90%／413.65%，日历回撤为 20.52%／22.69%。相较 MS251B 保住了大部分收益，回撤也更浅，但在有 HYPE 段未过线。仅 MS254C 满足入篮后四格要求，主窗等风险净终值却比正式版低 9.99%／9.38%。按主成本选出正贡献最大的三个区间切回正式后，五项双成本终值都落后。没有晋升建议。** 唯一正式组合仍为 MS185EM。本轮所有新版本仅为研究。未变更正式检阅、账户或委托。

以 MS251B 和 MS252L 为母版，保留 MS246S 和正式 MS185EM。每一个新方案都从自己的成交记录、库存和在途义务续算。按用户要求沿用原方法。日线确定交易意图，分钟用于模拟成交、计价及核对压力。常规执行每条重放覆盖 2,723,100 分钟。半导体和第三仓按日结算，盘中仅计相关义务。已撤销的日级近似方案只完成了输入准备，没有产生任何候选得分。

### 研究结论和全部证据

- [中文报告](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/report.md) · [交互对比，下载后用浏览器打开](MS256-view.html) · [研究进度](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/state.json)
- [研究协议](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/00-plan/protocol.json) · [母版复现检查](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/00-parity/proof.csv) · [前 813 期风险匹配](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/05-match/fit.csv) · [开发期锁定](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/05-match/results.json)
- [主窗及分段指标](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/07-metrics/metrics.csv) · [有 HYPE 四格要求](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/07-metrics/hype.csv) · [成交与资金费用](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/07-metrics/execution.csv) · [平均名义和预留归因](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/07-metrics/allocation.csv)
- [第一轮退出来源](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/01-source/screen.csv) · [第二轮双核传导](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/02-link/screen.csv) · [第三轮联合与收回](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/03-recall/screen.csv) · [第四轮精简](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/04-lean/screen.csv)
- [分配及回收频率](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/15-causes/effects.csv) · [机制拆解](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/15-causes/pairs.csv) · [逐期分流](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/15-causes/trace.csv) · [各腿净现金](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/12-attribution/cash.csv) · [双核竞争](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/13-merged/exits.csv)
- [八种执行情景](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/06-pressure/scenarios.csv) · [跨场景峰值](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/06-pressure/union.csv) · [合约压力预警](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/06-pressure/warnings.csv)
- [分段集中度](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/07-metrics/concentration.csv) · [区间胜率](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/07-metrics/windows.csv) · [时间滚动选择](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/08-checks/walk.csv) · [扰动和撤回](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/08-checks/checks.csv) · [切回双母版](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/14-withdraw/checks.csv)
- [累计家族 PBO](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/09-family/pbo.csv) · [DSR](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/09-family/dsr.csv) · [逐条验收](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/10-audit/gates.csv) · [结论](data/local/soxs_template/research/z8-ms253-256-transmission_20270101/10-audit/verdict.csv)
- [账本和策略实现](tools/soxs_template/z8_mul_book.py) · [双成本等风险](tools/soxs_template/z8_mul_fit.py) · [压力](tools/soxs_template/z8_mul_pressure.py) · [抗过拟合](tools/soxs_template/z8_mul_tests.py) · [资源检查](tools/soxs_template/z8_mul_serial.py)
- [上一批研究](https://github.com/chengquansen-comments/Quant/blob/c495f0d2fe99ed2347b426b01b038348534e46e4/research/z8-ms249-20270101/README.md) · [本包只读验证](verify.py) · [文件哈希清单](manifest.json) · [交付文件索引](files.md)

### 多对话共享并发

[运行约束](process-policy.md) · [共享进程占位](tools/quant_research_slots.py) · [并发复跑入口](tools/soxs_template/z8_mul_batch.py)

### 复核和复跑

将本目录保留完整，Python 3.10 及以上在本目录执行 `python -B verify.py`，可离线验证交付清单、协议、候选分流、净值、分段指标、等风险、压力与事件切回。无需账户资料。固定执行规模 75,000 U，净指数按日复合。主窗为 2021 年 10 月 6 日至 2026 年 12 月 10 日的 1,300 期，另列从 2021 年 5 月 3 日起的 1,409 期。包含代理、换仓和重叠阶段，均为已见历史。

逐笔重放另需 Quant 原工作区的同版策略组件、冻结上游、历史行情和本地研究数据。此包未附原始分钟行情或真实账户记录。全量运行须从未写结果的研究位置开始，已有阶段先验证再跳过。00-input 对应首批只读核对。此前未投入候选测算的 00d、00e 仅留档。使用项目指定 Python 环境及 NumPy 1.26，设置 MUL_N、OMP_NUM_THREADS、MKL_NUM_THREADS、OPENBLAS_NUM_THREADS、NUMEXPR_NUM_THREADS 为 1。下列顺序可按单进程复现。用户更新进程上限后，双母版撤回和现金归因改用 z8_mul_batch parent cash 运行，按内存与整机空位分配，最多合计六进程。每次开始前复核全机负载和可用内存。

```powershell
python -B -m tools.soxs_template.z8_mul_serial book parity
python -B -m tools.soxs_template.z8_mul_vector fit metrics causes tests family
python -B -m tools.soxs_template.z8_mul_vector pressure parent cash merge audit report
```

运行顺序只改变证据生成时间。每次均冻结源文件、版本、参数及上游结果，报告不修改策略登记。压力计算加速仅将整数索引边界校验改为数组最大值，原计算公式和策略参数不变。
