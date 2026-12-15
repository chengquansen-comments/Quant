# US-HOUSEHOLD-EXPECTATIONS 1.0 · 家庭的物价、利率、信贷和就业预期

采用[纽约联储家庭预期调查](https://www.newyorkfed.org/microeconomics/sce)的核心汇总工作簿，核对[新闻稿目录](https://www.newyorkfed.org/press/)。只发布衍生统计、时钟与哈希，引用和免责声明按工作簿 License 原文。家庭预期是主观调查，存款利率预期不是联邦基金利率，失业率上行概率也不是实际产出。R874 对照 2013 年 6 月至 2026 年 11 月的月份与公告时间，只有标题和新闻稿主体支持的相同调查月才有时间代理。按公告日留足两个完整日，研究月末 t 只看经济月 t−2。新闻稿登记不能证明今日汇总数据的每个小数位均为原值。R875 比较公告里报告的一年期通胀预期、失业率上升概率与近期拖欠风险，核验同月题目口径、有效样本、缺期、四舍五入和异常变化。未通过原值验证的字段保持集合档诊断，禁止宣称实时。
R876 由家庭预期的未来一年信用更难比例减更容易比例、储蓄账户利率上升概率、美国失业率上行预期和一年期通胀预期这四列，量度各自三个月变动及同步或先行关系。R877 各轴须连续两次同侧才切换方向，缺档重启，以零为主，0.10 和 0.25 个百分点为敏感性。对比后续六个月的首次确认是否早于对应经济首月。R878 独立比较调查信贷和信用评级差、工商业贷款及房地产信贷的关系，先用同月再用月末以后完整三个月，目标按 R860，缺档不填。R879 预测调查月末 t 后三个完整月的实际工业产出、物价、利率、信用利差。S 为当时本轴三月变化，C 为全部四轴、期限差和两类贷款合计增速，均加四项调查的变化。R880 美国市场、银行、电子元件、石油和黄金矿商，目标与 R865 相同，S 取上月为止三月变化，C 再加过去一年市场累计回报与月均方根、同时点四轴及期限差。S、C 分别加四项调查。
R881 至少 48 个月训练，标签 t+5 严格早于当期，最后 2026 年 11 月。标准化岭 4。至少 96 个评分、八年，均方误差改善至少 1%、绝对误差亦改善，胜历史均值以及宏观上期或市场零变化。删除任一年、最佳两项、两段不重叠六个连续原点、疫情、三相位须改善。若月档无法核实原始口径，以采集限制阻塞，继续报告诊断，不能降低门槛。

Source:  Survey of Consumer Expectations, © 2013-2026 Federal Reserve Bank of New York (FRBNY).  The SCE data are available without charge at http://www.newyorkfed.org/microeconomics/sce and may be used subject to license terms posted there. FRBNY disclaims any responsibility for this analysis and interpretation of Survey of Consumer Expectations data.
