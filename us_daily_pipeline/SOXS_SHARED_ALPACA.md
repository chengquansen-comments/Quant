# SOXS v11.2 与美股日报共用 Alpaca SIP 底层｜v1.0

## 唯一采集入口与隔离

同仓库使用同一 `us_daily_pipeline/alpaca_collect.py`、同一 Alpaca SIP 历史日线 API、同一套 Actions Secrets：

- **原美股日报**：18 个标的，默认 `us_daily_pipeline/output/`，保持原来的 MD 策略注册表与研究池，不将 SOXS/SOXX 强行加入十大策略候选。
- **SOXS 冻结验证**：SOXS、SOXX、QQQ，使用 `US_SYMBOLS=SOXS,SOXX,QQQ`、`US_OUTPUT_DIR=output/soxs`、`US_START_DATE=2026-08-05`、`US_MIN_BARS=16`。
- 工作流：`.github/workflows/us-daily-market.yml`，两次调用的都是相同采集器，产物一起上传到同一 `us-market-evidence` artifact；不重复开发行情 HTTP/鉴权/分页/30日分片/重试。

## 数据合同

源为 Alpaca `/v2/stocks/bars`，`timeframe=1Day`、`feed=sip`、`adjustment=split`。仅使用完整美东交易日收盘后的日K；不允许静默回退至 IEX、Yahoo 或未校验数据。

`python us_daily_pipeline/soxs_forward_bridge.py` 读取 `output/soxs/SOXS.csv`、`SOXX.csv`、`QQQ.csv` 和同目录 `alpaca_audit.json`，输出：

- `output/soxs/soxs_forward_alpaca.csv`：`date,SOXS_open,SOXS_close,SOXX_open,SOXX_close,QQQ_open,QQQ_close,source,quality`。
- `output/soxs/soxs_forward_audit.json`：`status`、数据窗口、交易日数量、原始文件与标准化文件 SHA256、锚点与 XNYS 日历检查。

**阻断条件**：不满足 SIP PASS/拆股口径、三标的不齐/日历不一致、缺失或重复日K、8月6日冻结基准价及8月7日衔接价不匹配、不完整当日数据。不能把存在拆股断点的数据用强行缩放蒙混过关。

## 回放入口

本仓库只负责共用行情采集及可审计标准化，不修改 SOXS 冻结量化策略的源码及参数。将 Actions artifact 中的 `soxs_forward_alpaca.csv` 提供给既有 v11.2 研究包（包含 `upstream_v110.zip`）：

```bash
python v112_forward_engine.py --prices /path/to/us-market-evidence/soxs/soxs_forward_alpaca.csv
```

v11.2 原引擎仍负责：2026-08-06 截断周四不得提前确认周收盘、周五 2026-08-07 正确收盘确认、次交易日开盘成交、原冻结仓位状态、v8.7/BOOST50/LAG1_FROZEN 三路径（50%与60%底仓）。

**绝不在日报 Actions 中生成真实交易指令**。`orders_enabled=false`。训练截止为2026-08-06；截至2026-10-12新增行情属于后验追溯，不视为规则冻结后实时前瞻。

## 验收

```bash
python -m unittest discover -s us_daily_pipeline -p 'test_*.py' -v
# CI 和定时任务均安装 exchange_calendars，供 XNYS 交易日连续性校验。
# 只有已配置 APCA_API_KEY_ID / APCA_API_SECRET_KEY 的 Actions 才能跑真实 SIP。
```

9项纯离线新增门禁测试覆盖正常标准化、IEX拒绝、adjustment拒绝、价格断点、日K缺失与重复、未收完日K、三标的末日不一致及不可覆盖已有标准化输出。

GitHub Actions Secrets 原样复用：`APCA_API_KEY_ID`、`APCA_API_SECRET_KEY`；不提交凭证，严禁打印 token。

**发布标准**：离线单测通过不等于真实采集 PASS。合并后在现有工作流跑出新的 `output/soxs/alpaca_audit.json.status=PASS` 及 `soxs_forward_audit.json.status=PASS`，才宣布真实 Alpaca 数据接入成功。若8月冻结价格因后续拆股发生变化，按 FAIL 处理，先进行独立企业行动/复权核验。
