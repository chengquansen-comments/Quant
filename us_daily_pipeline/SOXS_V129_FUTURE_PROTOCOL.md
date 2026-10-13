# SOXS v12.9｜真实未来前推证据链，冻结 2026-10-13

- **历史冻结点：2026-10-12 美股收盘。** 此日期及以前全部只能归类 `BASELINE_ONLY`，不能声称独立未来OOS。
- 正式信号首次允许日：2026-10-13 或以后美股**完整收盘**且 Alpaca SIP `adjustment=split` 通过原 `soxs_forward_bridge` 三标的连续会话核验。
- 只读取既有主线 `US Daily Market Evidence` 最近成功 run 的 `us-market-evidence` artifact，不新建价格数据源或行情 CSV。
- 所有指标严格按照当时观测：宏观历史版本日为信号日之前**两个完整 NYSE 交易日**；资料只能用于日期级PIT，不能宣称完整分钟级发布时间认证。
- 宏观审计独立查询 VIXCLS、DGS2、DGS10、BAMLH0A0HYM2、NFCI、ANFCI、NFCICREDIT；保存每个原始响应SHA256。FRED失败时标UNKNOWN，禁止替补。
- 不使用 STLFSI4 的2018历史作为当时可见值；冻结十条 v12.7 结构信号原特征定义没有在日常 GitHub 账户引擎中认证，因此此工作流不输出v12.7可交易结论。
- 记录证据：官方原始响应、来源run ID/commit、Alpaca三原始文件哈希/桥接内存哈希、冻结阈值、当时收盘市场价格、当前预注册风险状态、禁止的交易动作。
- 盘后写入 GitHub **单独的** `research/soxs-v129-journal` 分支，按日期只新增，不覆盖已有记录。GitHub artifact保存审计输出。失败时明确 BLOCKED，不合成零信号。
- `v1.9` 原冠军和现有挑战者均未修改。不存在完整账户 L3 接入时，所有账户层归因均明确 BLOCKED；仅允许先累计未来价格观察，H20未成熟的结局必须是 PENDING。
- 永远 `orders_enabled=false`、`promotion=KEEP_V1_9`、`independent_oos` 只在通过时间与数据门禁、日期>历史冻结点时才是 true；真实未来与以前已看过的历史不混算。
- 自动验证任务不得修改生产策略文件，不从非Alpaca源补行情，不下载或储存任何GitHub/FRED/Alpaca密钥。
