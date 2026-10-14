## GitHub Actions 清理与运行策略（2026-10-14）

- **仓库内唯一保留的 Bit浪浪工作流：** `.github/workflows/bitlanglang-okx-shadow.yml`，仅北京时间 **08:13**（UTC 00:13）每日自动采集一次 OKX 完整 UTC 日线、原榜前十、观察池、季节与三项硬门槛、买点研究状态。使用 `[self-hosted, Windows, X64]`；**NO TRADE**。
- **已从 `.github/workflows/` 删除其余31个 Bit浪浪历史工作流 YAML**，包括旧版市场扫描、5分钟轮询、模拟盘、备用数据、研究回测与旧CI。其策略代码、历史数据和 Git 提交历史保留，不再显示为可手动触发的独立工作流。
- **零5分钟数据：** 唯一保留的每日工作流不读取任何5分钟成交/Mark K线；禁止恢复自动5分钟轮询或自动下单。过去失败/已排队的 Actions 运行记录不因 YAML 删除而被撤销或退款。
- **采集成功仍待验收：** Windows 自托管 Runner 之前出现 codeload SSL 及 PowerShell 执行策略故障。现工作流使用本地 Git/Python 与进程级 PowerShell 参数，只有通过测试、完整日线和0次5分钟请求检查才写入隔离观察分支；未验证新日报之前不能视为数据源已恢复。
- **保留其他项目：** SOXS、美股相关 workflows 完全不变，若共享同一自托管 Runner，其作业可能影响 Bit浪浪的排队时间。旧工作流恢复方式详见 `bitlanglang/WORKFLOW_CLEANUP_2026_10_14.md`。

# Bit浪浪策略｜真实行情与只读交易信号研究 v3.1

基于用户提供的《Bit浪浪4000万交易系统核心逻辑拆解》。目标：自动生成有据可查的**每日观察日报和条件交易计划**，绝不自动下单，不编造收益或信号。

## 数据与执行

- 当前 GitHub Actions：仅 Windows 自托管 OKX 每日 08:13 筛选；可手动触发同一日报；旧版 Binance/OKX 流水线作为历史代码保留，已不再定时或推送自动运行。
- Binance Spot USDT 24小时滚动涨幅前十（除 BTC/ETH）；逐一检查至少90根已收盘日K，不足则向后递补，**同时完整保留原始涨幅前十与排除名单**。行情源异常时尝试 OKX；不同来源的合约mark不混用。
- BTC/ETH与10个可研究候选：日线先行，每币至少90根完整已收盘UTC日K；**只有市场春夏许可通过，且至少一只原榜山寨币最新完整日线三项硬指标全部通过，才启动5分钟行情请求**。未达标时BTC、ETH及所有山寨币的5分钟K线请求数均为0；达标后只获取合格山寨币的5分钟K线，币安每币至多请求500根（OKX每币至多100根）。绝不造K线，任何缺数据均拒绝交易。
- 尝试读取 Binance 公共USDT永续合约交易状态和实时标记价；API受限或标记价超时则拒绝交易，不阻断观察日报。

## 原规则与工程代理（不是原作者给出的全部数值）

1. BTC温度代理：最近BTC日K多空结构、20日均线、7日涨幅及近期确认突破。
2. 14日盘整及历史箱顶，工程参考箱体宽度上限35%；检查上方阻力。
3. BTC首波启动伴随放量、近期BTC回撤期间候选币相对抗跌。
4. 买点一：>=3倍前7日量突破，**随后第一次**完整回踩箱顶±3%，失守关键支撑则取消；不在突破瞬间追涨。
5. 买点二是**小分歧**：首次或第二次短期回调后的确认回升；**不是RSI背离**。回调深度3%–15%为研究参数，第三次禁入。
6. 买点三：大分歧后箱顶附近两次冲击失败、回踩下三分之一不破前低。
7. 5m拐点：局部低点 + 后续三根K不破低 + **独立的下一根阳线突破前高**。
8. 合约风险门控：mark来源/合约种类/状态/5分钟时效校验；与现货参考价价差≤0.75%；止损在拐点低下0.75%，山寨杠杆≤min(10%/止损距离,5倍)。两档目标必须来自过去已确认的日线阻力，平均R≥3。
9. 一次只持一笔，资金三分隔离；**系统无法读取账户当前仓位，不发可自动执行指令**。

任何重要证据缺失就输出 NO_TRADE、逐币拒绝原因。即使全部研究门槛通过，输出也只是 CONDITIONAL_SIGNALS，不会直接执行。

**2026-10-14 采集门控修复：** 旧版`scan.py`此前在日线判断之前，无条件请求BTC、ETH及前十山寨的5分钟现货K线；`okx_shadow_v1.snapshot()`也会在没有合格山寨时无条件请求BTC合约5分钟Trade/Mark。两处已修复：旧日线行情工作流先计算**春夏许可 AND 最新三项硬指标**，仅对合格山寨币提取5分钟K线；OKX影子日线任务则**彻底取消所有5分钟请求**，五分钟独立工作流已从 Actions 清理，不再进行五分钟自动监控。日线与Funding不因5分钟跳过而取消。每次采集记录`five_minute_preconditions`、`five_minute_collection.five_minute_api_requests`（旧市场流水线）或`daily_snapshot_5m_market_api_requests`（OKX影子日报）。离线回归为`test_scan_5m_gate.py`和`test_okx_shadow_v1.py`；所有研究信号仍为NO TRADE。

## 输出与验收

旧版 Actions 附件 `bitlanglang-market-evidence`（仅历史运行可查，新版不再生产）：
- `evidence.json`：不可伪造的原始K线、原始榜单/递补榜单和可选的公开标记价；
- `daily_report.md`：BTC温度、前十筛选、买点、风险门控和拒绝原因；
- `signals.json`：各项规则的机器可读状态及条件交易计划；
- `backtest_audit.json`：历史覆盖审计和缺失项。

自动流水线：静态编译 → 风控单测 → 真实行情采集 → 形态单测 → 日报 → 形态识别 → 合约风险门控 → 回测覆盖审计 → 结果验收 → 4文件归档。

## 重要风险与研究边界

- 当前仅有单日排名及有限回溯K线，**不能以今天赢家回填历史排名进行不偏的回测**，不可宣称独立样本外年化收益/最大回撤。
- 盘口、手续费、滑点、资金费率、下单可成交性和账户现仓仍需另行核验。
- 一些人工形态已做量化代理，但需要额外walk-forward及人工抽样核查确认能否准确复现策略。
- 单份资金分离不能保证极端风险的最大损失被严格限定；实际保证金与合约清算、跳空均可能导致超预期损失。
- 代码默认只读；**绝不含 API 私钥、下单功能或绕过风险门槛的手工注入**。

回归测试：`cd bitlanglang && python -m unittest -v test_trade_gate test_structural`（后者需先采集 evidence.json）。


## 历史回测正确选币原则（2026-10-13校正）

**不要引用历史回测 v0.1 固定16币池的53笔收益作为原始交易系统业绩。** 该版本使用事后固定样本、非历史真实全市场涨幅榜，存在选币幸存者/前视选择偏差。旧报告仅作为错误基线保留。

正式历史筛选实现：
- `historical_pit_universe_v1.py`: 从 Binance 官方公开S3归档枚举**历史全部USDT交易对**（包括当下可能下架的币），不使用今天的名单过滤历史。
- 每个UTC日线收盘后，依据当时及以前可得的两个已收盘日K重建**当时的原始全市场24小时涨幅前十**；不因前十币种历史不足而从第11名补选。
- 对原前十币独立检查①14日盘整、远离历史近端压力代理，②BTC第一波同步放量代理，③BTC回落相对抗跌代理；必须三门槛同时通过，**然后**检查三种买点。
- `historical_pit_trade_v1.py`: 仅对上述历史前十+三门槛+买点合格候选使用**下一交易日**合约5m入场与mark止损回测，持仓只允许一笔；数据缺失严格拒绝。
- GitHub Actions独立执行 `.github/workflows/bitlanglang-pit-universe.yml`，保留各日原始前十、拒绝理由、真实行情文件SHA与逐笔交易账本。

**局限：** UTC日线收盘时点的close-to-close 24小时涨幅是历史重建代理，不是交易所任意盘中滚动24h ticker快照；历史状态只由有实际K线证明，缺乏历史exchangeInfo精确状态；主观形态/上方压力的量化阈值属于研究代理；20日超时退出是研究额外规则而非原MD。当前只完成短期试运行，不能宣称历史2025—2026完整无偏回测、真实年化收益和回撤。


## P1 全周期历史真实选币与连续回测（2026-10-13 已验收）

- 工程入口：`historical_pit_universe_v1.py` → `historical_pit_continuous_v1.py`；单测：`test_historical_pit_universe.py`、`test_historical_pit_trade.py`、`test_historical_pit_continuous.py`。
- 已成功的全周期 Actions：`.github/workflows/bitlanglang-p1-full-history.yml`，验收 run **38316072031**，覆盖2023-01-01至2026-09-30共**1369个自然日**，每日原前十+历史观察池不跨月清零；期末不强制平仓。
- 官方 Binance 归档：历史共枚举755个USDT交易对前缀，读取并校验19,438份月度现货K线归档文件（保留每份SHA256）；通过记录每日13,690个原榜单席位。严格无未来数据选币，不以今天的16币种倒填历史。
- 历史研究代理共1021次当日满足三个龙头门槛，观察池6814币日，606次买点候选；合约5分钟/两档3R条件后执行92笔已平仓交易。
- **研究性结果，绝非原始MD的最终收益承诺：** 账户累计收益+88.6513%，胜率33.696%，Profit Factor 1.2815；逐日盯市最大回撤-49.9872%，已观察5分钟mark低点回撤-50.9006%。年度账户收益约2023 +73.76%、2024 -37.67%、2025 +178.65%、2026前9月 -37.49%，波动及回撤很高，**不可晋级实盘**。
- 使用成本假设单笔双边合计20bp；**没有**历史资金费率、保证金清算与真实成交簿建模。三硬门槛中的箱体宽度35%、上方压力8%、量1.2倍、观察池保留30天等系单独标记的研究代理，尚未验证能完全复现原MD的主观判断。
- 本版新增5分钟mark盯市权益、跨月跨年账户复利、一笔在途交易互斥、缺失持仓数据fail-closed；不使用原MD之外的20天强制退出。
- 附件 `bitlanglang-p1-full-history-2023-2026`：`historical_pit_universe_v1.json`（每日10强与每个官方月归档SHA）、`historical_pit_continuous_v1.json`、`historical_pit_continuous_trades.csv`、`historical_pit_continuous_nav.csv`、两个Markdown报告。
- 下一阶段P2是按原始MD逐条复现/人工样本核验三硬门槛、三买点和两档压力止盈；P3之后才允许独立Alpha寻找及稳健的walk-forward。


## C级全天候模拟盘（2026-10-13 研究执行层）

- **执行入口（纯模拟、无下单接口）**：`paper_market.py` → `paper_shared.py` → `paper_engine.py` → `paper_runner.py`。
- 历史P2的 `reconstruct/evolve_watchlist/hard_gates`、`three_setups/find_turn/targets` 函数直接复用到实时模拟盘；Binance全部活跃Spot USDT币的两根**已完整收盘UTC日K**参与历史基线同口径的榜单重构，而不是每天固定Top10或当前16币。首次启动观察池只有上线后实际观测的入选事件，30天后才具备完整滚动入池窗口。
- Binance USD-M公开5分钟交易K线、Mark K线和实际已结算Funding：现货+合约同一交易所，不混用；错过新5分钟bar的开仓时效不补成交，在仓缺Mark则HALT。
- 原P2三分隔离账本、单次一笔、≤5x、Mark止损优先、TP1减半提保本、TP2余仓平仓及资金达到翻倍里程碑才升档。审计日志哈希链与原子持久状态；可对照`test_paper_c.py`。
- 离线全链路测试：[C Paper Engine CI](https://github.com/chengquansen-comments/Quant/actions/workflows/bitlanglang-paper-ci.yml)。**已通过，并不等于真实常驻运行。**
- **在线部署受限：** [第一次Hosted-run](https://github.com/chengquansen-comments/Quant/actions/runs/38332324281) 访问Binance USD-M `/fapi/v1/time` 获HTTP451；因此托管GitHub的5分钟Job默认禁用。保留首个模拟账户的[HALTED状态与证据](https://github.com/chengquansen-comments/Quant/blob/bitlanglang-paper-state/latest_status.md)，不可隐瞒或重置记录。需要在合规可访问Binance公共合约API的常驻Linux主机上部署[systemd定时器](deploy/README.md)，并做实际连续在线验收后才可以称C级全天候模拟盘投入使用。
- [C阶段工程与上线状态报告](C_PAPER_LAUNCH_ACCEPTANCE.md)。**P6人工标注已按用户决定跳过；P10不可可靠回测的历史微观结构研究不继续。No live keys, NO_REAL_ORDERS, NO_LIVE_APPROVAL。**
