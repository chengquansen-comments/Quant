# 美股十大策略｜同期标普 / 纳指市场收益基准 v3.0

## 定义：市场基线与参数基线不能混淆

本项目唯一可以称为策略收益 **市场基线** 的，是与每个策略研究事件严格同起止日期的指数收益：

- **SPY**：标普500指数可交易ETF代理（不代表标普500全收益指数）。
- **QQQ**：纳斯达克100指数可交易ETF代理，**不是纳斯达克综合指数**。
- 两组基准均须用已核验Alpaca SIP日线的拆股调整开盘、收盘价，不得混合raw、IEX、未来收盘价或插补缺失日期。
- 原始参数组（价格≥5美元、20日平均成交额≥1000万美元）只用作“提高价格或流动性门槛后是否改善”的**参数对照组**，不是收益市场基线。

## 收益计算

对每个真实历史观察事件，`s=+1` 表示做多，`s=-1` 表示做空：

```text
R_stock_net    = s × (P_stock(exit_close) / P_stock(next_open) - 1) - 0.003
R_SPY_side_net = s × (P_SPY(exit_close) / P_SPY(next_open) - 1) - 0.003
R_QQQ_side_net = s × (P_QQQ(exit_close) / P_QQQ(next_open) - 1) - 0.003

Excess_SPY_direction_matched = R_stock_net - R_SPY_side_net
Excess_QQQ_direction_matched = R_stock_net - R_QQQ_side_net

R_SPY_long_net = P_SPY(exit_close) / P_SPY(next_open) - 1 - 0.003
R_QQQ_long_net = P_QQQ(exit_close) / P_QQQ(next_open) - 1 - 0.003
Opportunity_vs_SPY_long = R_stock_net - R_SPY_long_net
Opportunity_vs_QQQ_long = R_stock_net - R_QQQ_long_net
```

成本假设：股票与方向匹配的指数交易都假设每边15bp，双边30bp。因为成本对称，同方向超额收益的基础计算会相互抵消；额外考虑策略侧再增加双边30bp成本压力。真实空头借券费用、冲击成本、行业/风格beta、杠杆及组合层相关性都未建模，禁止称其为净实盘alpha。

## 阈值再评估（禁止挪用留出样本）

- 股票筛选门槛继续保持：总市值≥10亿美元（C组≥20亿美元）、股价≥5美元、ADV20≥1000万美元、普通股。**市值不参与本轮历史调参**，因为历史PIT证据尚不足。
- 研究网格：股价5/10/20美元 × ADV20 1000/2000/5000万美元，共9组。
- 训练5周，隔离1周，验证2周，隔离1周，留出3周。
- 训练期相对 **SPY和QQQ两个市场基准** 都必须表现为正的同方向超额净收益，且相对原参数组的市场超额均值提升≥15bp、尾部不得明显恶化。
- 验证期能够否决训练期挑出的一个候选。留出期仅作审计/安全否决，**不能二次选择参数**。
- 样本量、每周超额稳定性、收益分布中位数、最差10%事件及额外30bp策略侧滑点都纳入验收。
- 任何影子参数即使通过回顾期两指数考核，历史PIT市值与独立未来OOS尚未通过之前，**正式门槛不修改，自动交易关闭**。

## 数据与代码

- 同期指数行情采集：`us_daily_pipeline/collect_market_benchmark_sip_v1.py`，优先复用相同冻结Alpaca SIP历史分片，缺失时才请求Alpaca已观察历史数据。
- 指数超额回测：`us_daily_pipeline/market_benchmark_walkforward_v3.py`。
- 回归校验：`us_daily_pipeline/test_market_benchmark_walkforward_v3.py`。
- 生产工作流：`.github/workflows/us-market-benchmark-walkforward-v3.yml`。
- 2026-10-12来源研究：`US Ten Strategy Purged Threshold Research` run `38410022442`（仅事件源已验收，**尚不是指数超额报告**）。

## 状态与阻塞

v3代码及自动化工作流已提交；GitHub Actions run `38490120107` 失败且没有产生执行步骤或日志，无法证明代码已经运行或指数行情成功采集。**在核验工作流通过之前，不发布任何伪造的SPY/QQQ超额收益数值，不认定新参数冠军。** 这与v2已成功的未校正指数的绝对收益研究是两种不同状态。
