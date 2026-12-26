# SW01 证据与复现索引

[三仓战略与交易评价](README.md) · [计量手册](measurement.md) · [前瞻空表](forward.csv) · [离线看板](catalog/SW01.html) · [交付哈希](manifest.json)

### 版本与依据

- 固定研究为 `Z8.SW01@1.0.0`，唯一策略为 `Z8.J01-vote-style25@0.1.0`，不对策略做变体搜索。基线模式为正式只读。实现依据为 Quant 工作区《系统总体拓扑结构》6.2、《策略数学引擎》的组合风险贡献与资本守恒、J01 默认组合检阅、Z3 决策时钟和 V7 降频修订，以及《进化计算引擎》3.5 与 z2-robustness@1.0.0。下列历史研究材料用于核验已冻结观测。
- [固定上游提交](https://github.com/chengquansen-comments/Quant/blob/49e2afd61a3f2884b47aa0d05800ca615513ac78/research/z8-j01-20261225/Z8-WX01.md) · [五行 v1.0](../z8-j01-20261225/reports/z3/five-elements-cycle-potential-v1.0.md) · [J01 规则导读](../z8-j01-20261225/J01-guide.md) · [只读手册](../z8-j01-20261225/runbooks/j01-official-review.md)
- [WX01 复核脚本](../z8-j01-20261225/verify_wx.py) 已校验 118 条账本、354 张卡、回撤、预留、成交、近邻日期与前沿。保留 WX03、05 的中止记录，分析采用原 r2 产物。参考 [J30 固定规模原协议](../z8-j01-20261225/data/local/soxs_template/research/z8-j30-fixed_20261225/protocol.json)、[10 万起原连续复利](../z8-j01-20261225/data/local/soxs_template/research/z8-wx03-review-r2_20261226/legacy.csv)、[94 期原生合约模拟](../z8-j01-20261225/data/local/soxs_template/research/z8-j31-exec_20261225/native.csv)。
- 本次协议 SHA-256 为 `1c5d6b792d459ba47b6a1ade948c622135b7db07f00fb9616919eb7d65039d11`。已先查阅历史及原排名可用性，再冻结派生口径并复算。新增的按当日预留封顶分母仅属事后说明，列名 bounded_plan_posthoc。原 10 万账本和 94 期原生样本只引用原结果。

### 数据表

表内未格式化的比例按 1=100% 读，金额单位 U，日期为纽约共同日。all/pre/post 分别表示全窗、2025-09-05 前、从该日起。每期由起始日归类。年度按起始日分组，首末年不满一年。G01–G13 由协议列出的左闭右开索引确定。

|主题|文件与口径|
|---|---|
|三仓与同跌|[归因](run/attribution.csv) 给出双成本全窗、前后段、逐年与 13 组。cash 为净损益，log_contribution 为可加对数贡献，tail_mean 为选定窗最差 5% 组合期内分仓平均贡献。|
|水|[水账](run/water.csv) · [覆盖](run/coverage.csv) · [逐起点](run/forecast.csv) · [再生](run/rebuild.csv)。through 是最后一条训练标签结束日，future 两列只供验证。spaced 为非重叠抽样。open=1 的时长为下限。|
|木|[四币及六项](run/assets.csv) · [月初排名输入](run/months.csv)。第三仓 closes 含期末价格，eligible_days 为合资格决策日数，rank1 是当段月初次数。negative_cash 为所有亏损期之和，不能解释为试错净损失。|
|环境与机会|[分周期](run/cycle.csv) · [逐次修复](run/events.csv) · [成功与失败](run/wood.csv)。fast 为 5、21、42 时分别配 21、63、126。最多只删去本组贡献最大的三次，空集留空，未重放交易。|
|原始审计摘录|[组合卡](run/wx_metrics.csv) · [执行扰动](run/wx_stress.csv) · [原生重叠](run/wx_native.csv) · [势能误差](run/wx_calibration.csv)。四表由原 WX03/04 对应行摘录。|
|绑定|[协议](run/protocol.json) · [结果](run/results.json) · [精简模拟证据](run/evidence.npz) · [目录记录](catalog/backtest_record.json) · [看板绑定](catalog/SW01.binding.json)|

### 独立复核

按 Git 原始字节保留本目录结构，避免换行转换。进入本目录，使用 Python 和 NumPy，原机 NumPy 1.26.4。以下命令无需交易许可、账号、外部行情或上游源码。

```text
python -B audit.py
python -B render.py
python -B audit.py
```

[复算程序](audit.py) 校验协议、结果、代码和证据哈希，核对三仓与净值恒等式，重算 14 张表并逐格比较。数字容差为相对 1e−9、绝对 1e−10。[看板生成](render.py) 只读取已封存表，产出单个本地 HTML，GitHub 文件页需下载才能交互。

证据压缩包内 dates 为 1,301 个共同日。book、trace、held、flow、order、inv、cal、nav 的首轴为主、压成本。book 第 0 列为组合损益，1–3 加密、V7、第三仓，4 预留，5–7 第三仓、加密、V7 名义，8 总名义，9 期末正差，10–13 总计与各仓换手，14–17 成交费、资金费现金流、调拨费、第三仓交易费，22 为期末核心压力，23–24 为 V7、加密倍率。trace 前八列为模型空间、预留、旧仓、目标、期末名义 U、净售 U、专项可回拨 U、专项已回拨 U。每成本的 core 为七腿目标，coin 为四币库存 U 与损益 U，sat 为六项目标比例、期末持有比例及损益 U。score 保留六项当时排名得分，valid 为当日有价标记。另含旧周期、外尺、修复起点及原审计摘录。

### 原工作区提取

需要已封存的历史引擎、行情、模拟缓存和登记。原 Quant 根目录下依次运行 [freeze.py](freeze.py)、[extract.py](extract.py)、[seal.py](seal.py)，均加 `python -B research/z8-sw01-20261226/` 前缀。既有协议和结果只核验同值。原研究目录为 `data/local/soxs_template/research/z8-sw01_20261226`，看板和绑定存于同级 `backtest_catalog/z8-sw01_20261226`。发布时映射为本目录 run 与 catalog。完整引擎重放和从精简证据复算是两个层次。后者无须重建每分钟成交。未发布任何真实账户资料。
