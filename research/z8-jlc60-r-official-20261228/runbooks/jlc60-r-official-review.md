# R 正式只读检阅

2026-12-28 用户指定 `Z8.JLC60-R@0.1.0`。明确点名 R 或 JLC60-R 时使用。三仓研究基准仍为 JLR96，默认检阅仍为 J01，JYP06 与 Z3 的并列规则不变。各自使用完整的统一账户，禁止把不同策略的目标相加或拆分实仓。此次登记未授权委托、自动运行或生产实例。

## 身份与时钟

在 Quant 根目录和原研究环境执行。登记文件为 `data/local/soxs_template/research_champions/active_jlc60_r.json` 与同目录 `JLC60-R-v0.1.0.json`。保留 Python 断言。以下环境路径适用于本次核对的 NumPy 1.26.4 环境。

```powershell
$env:PYTHONPATH=Join-Path $env:USERPROFILE 'AppData/Local/QuantSaaS/research/numpy126-jlv'
$env:PYTHONIOENCODING='utf-8'
$env:OPENBLAS_NUM_THREADS='1'
python -B -m tools.soxs_template.z8_jlc60r_official verify
```

核对身份、两轮绑定、14 条模拟路径、六份分仓表、上游收盘和独立凭证。纽约 2026-12-28 是首个适用共同收盘，对应北京时间 2026-12-29 05:00。沿用 `z3-after-crypto@1.0.0`，当日美股实际常规收盘和 UTC 20:00 加密收盘都完成后决策。休市不增加决策。不得用小时行情确定交易点。

## 冻结版本

| 层 | 规则 | 组数 / 信号 |
|---|---|---|
| 加密 | JLC57-same，BTC、ETH、SOL、HYPE。保留原轮换、底部保护、弱势、放量与背离处理和 345 执行 | 6 / 8 |
| 半导体 | JLC56-cool，SOXX、SMH 短模块各 30%，SMH 方向 40%。保留顶部锁定，顶部与弱势过热防守分支在 200 日线上留半仓 SMH 等效，线下现金。保留原深跌进攻、等待和恢复，SOXS 空头保留负号 | 9 / 15 |
| 第三仓 | face，按 195 月选正分最高者 LLY、GLD、SLV、BNO，目标不超核准本金和交易上限。对照工具 LLY、XAU、XAG、BZ，先核对合约和数量单位。旧仓未平仍占用 | 1 / 1 |
| 组合 | ends 只用 63 与 252 共同期原方向票，各半权，平票算半票。基础请求 1.075 倍，增强 15%。统一账本按净义务审批 | 3 / 5 |

双核心分别按压力加权平均仓龄。6 至 18 期平滑扣留存，最多 25%，单期最多变化 12.5 个百分点。加密新增及第三仓沿用 80% 压力审批，V7 沿用 95% 压力线。V7 恢复首步 6.25 点、续步 12.5 点。跨日义务保留本期仓龄前申请减去压力审批明确拒绝部分，和实际未平义务取严。以上审批无法消除成交延迟或极端冲击造成的缺口。

## 独立凭证

1. `verify` 的 `waiting_first_close`、`upstream_missing`、`independent_inputs_missing` 都不可出目标。只读程序复核已完成的输入，未配置自动采集。首次需要独立核实本版上期状态和实际统一账户。仅复用与 JLR96 逐日对齐的审批公式，禁止读取其目标或账本补缺。
2. 输入包与实际快照仅存于 `data/local/soxs_template/private/jlc60-r/`。绑定 `parent`、`registration`、`strategy`、`clock`、`day`、`upstream` 摘要与 `decision_ms=source_end_ms`，使用 `main`。模块顺序为 `["Z8.JLC57-same@0.1.0","Z8.JLC56-cool@0.1.0","ends","face"]`，`allocation_windows=[63,252]`，`stage=post_allocation_pre_age`。只接收已核实的上游仓龄前申请，程序不从实仓反推原始信号。
3. 快照须在决策后、采集跨度不超过一分钟、距核验不足十五分钟。私有快照的相对路径和 SHA-256 分别写入 `snapshot`、`snapshot_sha256`。逐项核对 `assets`、`inventory_asof`、`reconciled`、`inventory_age`、`pre_age_core`、`prior_core`、`third`、`reserve`、`third_limit`。名义均按实际权益折算比例。首期提供本版前一个共同日的 `initial_state`，后续只接相邻凭证。禁止上传私有输入。
4. 完整核验后用同模块 `append <本地已核对输入包>` 记录，`targets` 只读本期与相邻上期。未核清第三仓在途、跨日断链、错误规则或缺独立收据均须停止。输出仅供检阅，`review_pending` 为真时逐项复核极端压力和实际退出能力。不得据此生成委托。

## 复核与局限

```powershell
python -B -m tools.soxs_template.z8_jlc60r_official replay
python -B -m unittest tools.soxs_template.test_z8_jlc60r_official tools.soxs_template.test_z8_jlr96_official
```

完整复核需要项目内原冻结行情、研究归档与依赖。固定 75,000 U 为历史执行规模，净值指数按每期组合收益复利。2021-10-06 至 2026-12-10 共 1,300 期，2025-09-05 切分 982 和 318 期。主压较低的共同收盘 Calmar 为 13.8394。两轮试验族的邻域结果分别为 2/4 与 6/6。累计去重 638 条路径的八分块 PBO 为 62.86%，执行延迟、126/252 期及事件集中度未过，独立前瞻为零。正式身份来自用户指定，量化验收仍为未通过。
