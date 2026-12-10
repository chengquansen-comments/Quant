# JM8 周期支撑与本轮因果审计

- JM8 研究冻结入口 tools/market/jm8.py 引用 jm7_btc。tools/market/jm7_btc.py 的 read_inputs 绑定 JM6 整合证据，tools/market/jm6.py 复用 JM5 integrated 的 build_targets。这里仅追溯源码和参数线，不把档位账本读入新模型。
- 原始 BTC 周期线自 tools/market/aiyuan_btc_cycle_aligned.py 的 decisions 逐日维护 EMA147，使用当日及已完成前缀的 SMA140 与 EMA147 较高者。tools/market/jm5_bear_cash.py 的 cycle_for 改的是确认边界和保底线的取值，未替换此 band 计算。原支撑带公式未见全历史回填或未来低点锚定。
- JM5 integrated 用 tools/market/jm3_floor_anchors.py 的 levels 构建保底分位线。当前及先前完成收盘构成滚动 730 日 25% 分位，先有 1,400 日预热。该模块另有周低点候选，只有完整左右窗口到达后才更新，未作为所选分位线输入。对照代码本身不验证归档行情的当日原始接收或补档。
- 本轮独立风险带以此前 1095 根完成日线拟合，锁定上一训练窗残差 Q10／Q90 后再与当期收盘比较。与 JM8 支撑带有不同的窗口、时钟和经济含义。
- 四个截止日同时完成参考价与 Binance 现货的未来价格扰动、前缀重算和标签成熟断言。未来减半事件从前缀输入移除，历史因子不变。2022-07-01 独立复算趋势中心及风险带。宏观、链上和情绪序列未进入本轮 A/B/C 的评价，单列可见性准备。
