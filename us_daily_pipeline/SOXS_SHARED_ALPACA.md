# SOXS v11.2 与美股日报共用 Alpaca SIP 底层｜v1.0

## 唯一采集入口与隔离

同仓库使用同一 `us_daily_pipeline/alpaca_collect.py`、同一 Alpaca SIP 历史日线 API、同一套 Actions Secrets：

- **原美股日报**：18 个标的，默认 `us_daily_pipeline/output/`，保持原来的 MD 策略注册表与研究池，不将 SOXS/SOXX 强行加入十大策略候选。
- **SOXS 冻结验证**：SOXS、SOXX、QQQ，使用 `US_SYMBOLS=SOXS,SOXX,QQQ`、`US_OUTPUT_DIR=output/soxs`、`US_START_DATE=2026-08-05`、`US_MIN_BARS=16`。
- 工作流：`.github/workflows/us-daily-market.yml`，两次调用的都是相同采集器，产物一起上传到同一 `us-market-evidence` artifact；不重复开发行情 HTTP/鉴权/分页/30日分片/重试。

## 数据合同

源为 Alpaca `/v2/stocks/bars`，`timeframe=1Day`、`feed=sip`、`adjustment=split`。仅使用完整美东交易日收盘后的日K；不允许静默回退至 IEX、Yahoo 或未校验数据。

运行 `python us_daily_pipeline/soxs_forward_bridge.py` 直接读取现有 `output/soxs/SOXS.csv`、`SOXX.csv`、`QQQ.csv` 和 `alpaca_audit.json`，**只写 `soxs_forward_audit.json` 元数据，不生成任何第二份价格 CSV**。

冻结 SOXS 回放可在内存中直接获取经验证的输入：

```python
from us_daily_pipeline.soxs_forward_bridge import load_verified_alpaca_frame
bars = load_verified_alpaca_frame("us_daily_pipeline/output/soxs")
# bars: pandas.DataFrame，包含 date, SOXS_open/close, SOXX_open/close, QQQ_open/close, source, quality
# 将 bars 直接送入冻结版 v112_forward_engine 的 build_context / run_forward
```

原采集器的三只ETF源数据就是唯一价格事实源；本适配层只负责在读取时校验、内存对齐与产生审计 JSON。没有二次下载，也没有中间标准化行情文件。

**阻断条件**：不满足 SIP PASS/拆股口径、三标的不齐/日历不一致、缺失或重复日K、8月6日冻结基准价及8月7日衔接价不匹配、不完整当日数据。


## 回放入口

本仓库的共用采集器输出原始 Alpaca 单标的日线。已有 v11.2 冻结研究包解压后，可通过本仓库新增的 **`soxs_v112_direct_runner.py`** 启动完整冻结账户计算；直接在内存里读取采集器源行情，不传入价格CSV。

```bash
python us_daily_pipeline/soxs_v112_direct_runner.py \
  --input-dir us_daily_pipeline/output/soxs \
  --engine-file /path/to/soxs_v112_forward/v112_forward_engine.py
```

冻结引擎文件来自原研究包；独立 Alpaca 仓库不复制20MB冻结上游模型，也不在普通美股日报任务中自动执行 SOXS 策略。研究包必须已有 `upstream_v110.zip` 及冻结指标依赖。该入口仅在读取时对原引擎的行情I/O作内存注入；不改交易决策函数。回放原本产生的研究报告/账本不受影响，**只是不再创建任何中间行情 CSV**。

冻结策略仍负责：2026-08-06 截断周四不得提前确认周收盘、周五 2026-08-07 正确收盘确认、次交易日开盘成交、原冻结仓位状态、v8.7/BOOST50/LAG1_FROZEN 三路径（50%与60%底仓）。

**绝不在日报 Actions 中生成真实交易指令**。`orders_enabled=false`。训练截止为2026-08-06；截至2026-10-12新增行情属于后验追溯，不视为规则冻结后实时前瞻。

## 验收

```bash
python -m unittest discover -s us_daily_pipeline -p 'test_*.py' -v
# CI 和定时任务均安装 exchange_calendars，供 XNYS 交易日连续性校验。
# 只有已配置 APCA_API_KEY_ID / APCA_API_SECRET_KEY 的 Actions 才能跑真实 SIP。
```

10项纯离线新增门禁测试覆盖内存对齐与禁止二次CSV、、IEX拒绝、adjustment拒绝、价格断点、日K缺失与重复、未收完日K、三标的末日不一致及不可覆盖已有标准化输出。

GitHub Actions Secrets 原样复用：`APCA_API_KEY_ID`、`APCA_API_SECRET_KEY`；不提交凭证，严禁打印 token。

**发布标准**：离线单测通过不等于真实采集 PASS。合并后在现有工作流跑出新的 `output/soxs/alpaca_audit.json.status=PASS` 及 `soxs_forward_audit.json.status=PASS`，才宣布真实 Alpaca 数据接入成功。若8月冻结价格因后续拆股发生变化，按 FAIL 处理，先进行独立企业行动/复权核验。
