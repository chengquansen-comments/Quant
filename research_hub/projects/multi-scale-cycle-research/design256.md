# R256–257 · SEMI-SHARES 1.0 · 行业基金份额与杠杆产品

[美联储有关杠杆 ETF 的研究](https://www.federalreserve.gov/econres/feds/are-concerns-about-leveraged-etfs-overblown.htm)讨论真实资金流如何改变再平衡需要。这里只检验历史份额变化提供的边际预测信息，不把份额变化直接当未来再平衡单。使用发行方公开 [SOXX](https://www.ishares.com/us/products/239705/ishares-semiconductor-etf-soxx) Historical 工作表、ProShares [USD](https://www.proshares.com/our-etfs/leveraged-and-inverse/usd) 和 [SSG](https://www.proshares.com/our-etfs/leveraged-and-inverse/ssg) 的 NAV History。后两只产品现行目标分别为同一行业指数日涨跌的两倍和负两倍，和 SOXS 的产品或基准有区别。三者不作 SOXS 真实申赎的替代标签。

R256 对齐 2016-10-13 至 2026-10-21 原始 SOXX 交易日历，留非交易日计数。对比 SOXX 股数及拆股边界、USD 与 SSG 公布千股值和 AUM/NAV 隐含的单位数，核对 prior NAV 与上期 NAV、精度、连续性、停更、疑似单位变动和集中度。跨 2024-03-07 的 SOXX 窗口无条件排除，其他单位断点需解释后才可用。保留下载时点的原件哈希，但不发布整档行情。不声称实时看到或无回填。

R257 两个连续变量为 SOXX 五会话份额对数变化、SSG 减 USD 的五会话隐含份额对数变化。合计变化用两者对数变化平均，作为共同市场活动控制。只取 t−2 收盘及之前数，目标为 t 日收为锚的 SOXS 五会话 R06 风险。先查非零和分离支持。S=Down、C=B 均为 SOXS 倒数价格特征，另加同期 SOXX 五日对数收益、五日绝对收益和两只杠杆产品平均份额变化，再分别加两个候选之一。另比 U、T、原 S、C 与两个变量同时加入的诊断。严格季初前 500 个成熟标签，发现段 end < 2023，screen.fit。两个对手都须 Brier 改善 ≥1%、复杂扩展胜所有原模型、至少三年且过半年正、逐删年及删两个最有利的 28 原点块后正、100 分离且 30 阳性。删除各自最大三次绝对输入变化的生效原点也须正。两个变量同族。未证历史可见性不得交易。
