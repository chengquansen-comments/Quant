# v3.0 M0–M1 预注册研究协议

版本 crypto-cycle-risk-recovery-m01@3.0。使用截止 2026-12-09 的日线档案。历史已参与前轮研究，使用 E2 口径。完整预注册参数与模型矩阵见 [机器协议](artifacts/protocol.json)。

| 任务 | 主目标 | 最低经济效应 |
| --- | --- | --- |
| A 机会 | 365 日对数收益 MSE，R2 同时对照回撤和 SMA365 | 同原点误差下降 5% |
| B 配置 | 同资金终值，独立报告单位、资金加权、时间加权和回撤 | 见 [配置协议](experiments/allocation_protocol.json) |
| C 下行 | 30 日最大不利波动 MSE，同波动率、下行波动率及 EWMA 对照 | 同原点误差下降 5% |

减半时间使用已发生区块，下一 UTC 日线才生效。1460 日是事前固定尺度。前高使用已经观察到的收盘价。价格风险带用此前 1095 日对数价格对数年龄拟合，并保存逐日预测及样本内残差带。因子考察登记相邻窗口，保留全部结果。信号以已结束日线计算，诊断标签从次日收盘开始。配置实验单列真实交易所日收盘代理，保留资金、执行延迟、现金收益和费用口径。

扩展窗口隔离 h 日，训练必须在隔离前成熟，测试标签在同折成熟。跨周期按实际减半分组。A 和 C 各自采用 Holm、HAC、分折区块自助法、分离标签与最大贡献区间／周期剔除。Positive economically meaningful common-window skill and Holm p <=0.05 across each task family, positive 95% block interval, minimum separated labels and positive complete-cycle folds, >=60% positive eligible folds, and positive skill after deletion of largest event and cycle. A R2 must pass on 365d vs both DD and MA365. Only complete cycles with >=2 separated scored origins count. Report point estimates and failed criteria regardless.

当前段允许预注册的 M1 价格／时间描述图和有限现货资金实验。多源综合、M5 市场修复二维、杠杆敞口和正式策略比较依后续证据推进。

协议 SHA-256 719ba0e24a65b194dcdcfebbe0987561c66b422a19f31248b4f64e686293bff0

配置协议 crr-allocation-screen@3.0.0，SHA-256 a60a855cf124178a58d4d27a271cc17104afae9ffe42299476d4d52eaba47090
