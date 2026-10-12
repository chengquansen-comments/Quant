# 美股收盘数据采集（Alpaca SIP）
GitHub Actions: **US Daily Market Evidence**。美东夏令时工作日 19:30 UTC / 冬令时 18:30 ET? 本 workflow 固定 23:30 UTC（夏令时 19:30 ET，冬令时 18:30 ET），收盘后执行。美股节假日可能复用最近完整交易日，报告标记实际日期。

## 必需仓库 Secrets
在 Settings → Secrets and variables → Actions 中设置：
- APCA_API_KEY_ID
- APCA_API_SECRET_KEY

不要把密钥提交到仓库、日志或 Issue。聊天中曾披露的密钥建议轮换后再存入 Secrets。

## 执行与验收
Actions → US Daily Market Evidence → Run workflow。完成后下载 `us-market-evidence` artifact，检查 `alpaca_audit.json` 的 `status=PASS`、`feed=sip`、每只股票至少220根日K、最后交易日期一致。401/403表示密钥或SIP权限问题，采集失败不输出买入信号。

当前仅采集原始 OHLCV 与20/55日突破候选，不等于完整 SEPA 交易信号。默认18只标的，非全市场扫描。可通过环境变量 US_SYMBOLS 覆盖。复权使用 split；需要另行处理节假日与异常日期及公司行动交叉校验。
