# Bit浪浪 C级全天候模拟盘｜工程验收与实际部署状态 v1.0

日期：2026-10-13。**结论：统一P2/P8模拟交易引擎、持续资金账本和5分钟只读行情运行程序已实现并通过GitHub CI；GitHub-hosted在线持续运行未通过，因为Binance USDⓈ-M公共API向该运行器返回HTTP 451。常驻主机安装/网络验收未完成，所以目前不是“已经运行的全天候模拟盘”。** 不允许用CI成功或空仓模拟资金替代实际在线状态。

## 一、C的实现范围与现有工程

| C模块 | 代码 | 已有证据 |
|---|---|---|
| 冻结P2全市场选币复用 | `paper_shared.py` + 原`historical_pit_universe_v1.py` | 使用原P2 `reconstruct/evolve_watchlist/hard_gates` 而非另写一套指标 |
| P2三买点、5分钟首次拐点、下一根5m开盘、3R止盈 | `paper_shared.py` + 原`altcoin_historical_v1.py` | 直接调用原`three_setups/find_turn/targets`；超过90秒绝不回填过去的虚拟入场 |
| Binance全市场历史当时口径每日榜单 | `paper_market.py` | 当日00:00 UTC后，从当前全部Spot TRADING USDT交易对逐一取两根已收盘UTC日K计算原P2日收盘close-to-close Top10，不用滚动24h ticker或现时16币固定池 |
| USD-M每5分钟行情与Mark | `paper_market.py` | 只读交易K线及Mark Price K线按时间对齐，缺失则拒绝新开仓；在仓回放缺口则HALT |
| 已结算Funding Rate | `paper_market.py`, `paper_engine.py` | 只读实际历史已结算`/fapi/v1/fundingRate`，资金率正付负收，计入当前剩余头寸；从不使用预测费率冒充真实结算 |
| 原三分仓固定档位+动态≤5x | `paper_engine.py` | 1/3合约模拟资金、2/3储备、盈利转出、亏损补足、账户整体翻倍才升级；固定每侧10bp成交成本研究代理 |
| 止盈与止损 | `paper_engine.py` | 使用历史P2 Mark低点止损优先，TP1半仓后保本，TP2余仓；同K线止损先于止盈 |
| 持久状态、原子写入和审计 | `paper_engine.py`, `paper_runner.py` | 完整hash-chain事件日志、序号、每天观察池/日信号、在途持仓、资金费率结算去重、重启状态保存；纯Python标准库 |
| 全天候运行入口 | `.github/workflows/bitlanglang-paper-live.yml` 和 `deploy/bitlanglang-paper.service/.timer` | GitHub调度原设计5分钟best-effort；由于HTTP451已对GitHub-hosted默认**停用**，常驻Linux 5分钟timer需授权机器实际部署 |
| 永久风控熔断 | `paper_runner.py --halt` | 停止并写入不可变账本；严重在仓行情缺口不自动恢复；仅公开行情故障、空仓情况下支持人工有据恢复 |

### 关键复现边界

1. **交易规则共用函数，不等于策略原作者主观判断已被验证**。P2本身是针对原MD的量化代理；原小分歧3%—15%及98%恢复属于研究假设而不是原文逐字阈值。用户已要求跳过P6人工标注，不会虚构人类基准准确率。
2. **实盘日榜单口径为UTC日收盘相对前一个UTC日收盘**, 是历史P2基线口径，而非当前滚动24小时Top10。全市场排名不可用或采集失败时绝不换成现时排行榜。
3. P2研究中的“曾经入池的龙头可在不再处于Top10时交易”，由持久化30日观察池实现。**全新创建账本时不会假设已经观察了过去30日的入池历史**；冷启动期间只能跟踪启动后真实日榜单陆续出现的已证龙头，日报明确显示冷启动覆盖状态。
4. 当前模拟开仓价使用刚开启的5分钟K线开盘价和对应Mark K线开盘价；GitHub调度晚到则超过90秒不模拟“已在开盘成交”。这保持可审计研究口径，却仍不是交易所真实成交队列或手续费等级验证。
5. 5分钟Mark历史缺口、旧仓位回放缺口、真实已结算Funding缺口不能直接补零；在仓致命数据缺失应永久HALT直到人工核实。

## 二、已真实完成的验收

- [C工程最后离线回归成功](https://github.com/chengquansen-comments/Quant/actions/runs/38332879756)：P2历史选币+5分钟逻辑复用、P8三分仓资金守恒、真实settled funding模拟、重复bar不双交易、历史漏bar拒绝、重启持续、正式执行前改用NEXT OPEN、操作员人工熔断，及多轮模拟时钟的日选币→入场→半仓止盈→余仓退出→资金划转完整E2E测试。
- 原P2历史1369日全期基线仍冻结，P8（+61.6623%，日内逐日回撤-39.6237%）及P9执行成本压力测试属于研究性回测，**从未宣称模拟盘已经得到任何实盘收益**。
- [第一次GitHub真实在线行情运行](https://github.com/chengquansen-comments/Quant/actions/runs/38332324281) 明确失败：`https://fapi.binance.com/fapi/v1/time` 返回 **HTTP 451**，即托管runner所在地的Binance合约公共API不可用。程序正确写入`HALTED`、不下单、不产生虚拟成交，事件账本成功推送到独立分支`bitlanglang-paper-state`。
- [实际账户模拟状态](https://github.com/chengquansen-comments/Quant/blob/bitlanglang-paper-state/latest_status.md) 在第一次在线运行时账户净值仍为**初始模拟10,000 USDT**，已完成模拟交易0笔。**不得报告为全天候在线成功。**
- 为避免浪费GitHub Actions额度，当前`bitlanglang-paper-live.yml`每5分钟调度默认受`BITLANGLANG_PAPER_ENABLE`开关保护：未启用时跳过托管在线Job；切勿仅打开该变量在仍然HTTP451的托管runner上重试。手动查询状态/熔断入口保留。

## 三、真正完成C投入使用还缺什么？

**唯一主要外部依赖：一台有合法网络权限持续连接Binance Spot及Binance USDⓈ-M公共REST API的常驻Linux主机，完成实际部署及连续运行验收。** 这不需要交易API Key，更不需要授权真实下单。

1. 在拟部署主机上检查 `curl -fsS https://data-api.binance.vision/api/v3/time` 和 `curl -fsS https://fapi.binance.com/fapi/v1/time` 是否均返回有效服务器时间。若当地交易所不提供合约服务，应停止并选择合规可用的交易场所及重新定义数据源，不应以跨所价格代替Binance原Mark价。
2. 确认可访问后，将本仓库签出到`/opt/Quant`，用专用低权限`bitlanglang`账户运行`deploy/bitlanglang-paper.service/.timer`；详见 [Linux运行说明](https://github.com/chengquansen-comments/Quant/tree/main/bitlanglang/deploy)。
3. Github在线首次失败账户已保存且HALTED，搬迁时只能在**确实无在途头寸**、已确认新主机行情可用后，将`bitlanglang-paper-state:state.json`完整迁入新主机并执行一次`--resume-flat '切换合规可用行情主机'`；**不能删除旧账本或者重置资金**。
4. 独立常驻服务运行后，验收连续完整日榜单刷新、5分钟迭代、无重复模拟成交、资金守恒、低频实时Funding到账、异常持仓熔断及手工熔断。初始30日观察池只含自上线开始实测入池的龙头，不回填未知前序历史，30日后才具备完整滚动观察池覆盖。
5. 如将来从VPS切换回GitHub自托管runner，必须停止前一个唯一写入者，迁移账本并单独校验sha256哈希链，避免同时两个“账户”重复计算资金。

## 四、当前交付与决策

项目已从 P系列历史研究转入**C级模拟盘软件工程**，不再推进P10历史盘口/强平研究。代码可运行、离线测试已通过、状态可持久存储且具备公开数据风控；GitHub托管环境受HTTP451阻断，不能标称在线投入使用。

**交付状态：C ENGINE READY；C CLOUD ALWAYS-ON NOT DEPLOYED；NO_REAL_ORDER；NO_LIVE_TRADING。**
