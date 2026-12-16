# EA-FLASH-INNOVATION 1.1 · 预报误差还是原始快报变化

SOXX 及其相对 SPY 的 63 日变动对两个本地预报分解、两个价格起点均显示对 S 与 C 的局部改善，但扩展复杂模型未胜简单价格对手。立即冻结两个资产同一历史。独立脚本 review1802.py 仅从 r1724/history.csv.gz（cut=25，wait=0）、r1790/forecasts.csv.gz（h=0，delay=0，energy=0）、r1637/earlier.csv 至 2017-07 含当月及 r1631/published.csv 其后公告，按原始行情重建。不看 R1795 到 R1801 程序、结果。允许读 source18.py、snapshot.json、r423/assets.csv 校验原始行情。首次信息使用已经生成的历史滚动预报，不重新训练宏观模型。

version=late 的快报估计为 R1724 latest+Sx；early 为 R1790 main+Sx。month 取两者共同目标（late 的 target、early 的 month），去掉 2026-01 至 03。各自 estimate 为原历史估计的 origin，day 为相同目标月 HICP FLS 公告日，已知值 B 为上一统计月正式 FIN。预计变化 expected=估计−B，error=当次快报同比减估计，raw=当次快报减 B。days 为 day−estimate 的自然日。ready 为 day 后一天卢森堡当地 00:00 转 UTC。

行情取本地 data_center 的 bars，source=alpaca、market=us_equity、adjustment=split、interval=1d，symbol 为 SOXX、SPY。按 symbol 和 session，若同日有不同价格记录，整日隔离，相同记录仅留一份，要求 quality=PASS 且价格和量合法。exchange_calendars 的 XNYS 实际日历，2016-10-01 至 2026-10-21。价以 100×自然对数，SOXX_SPY 为二者相减。j 严格早于 day 的最后交易日，i 为严格晚于 ready 的首收盘。delay=0/1，origin=i+delay，终点 end=origin+63 个交易日。j−63 至 i，origin 至 end 整窗不得缺价。mature=end 收盘后 72 小时且严格早于北京时间 2026-12-16 00:00。四种分组分别训练，n_train 为以前 mature 严格早于 i 收盘（两延时都用 i）的条数，至少 24 条才评估。truth 为终点减 origin 的价格对数比乘 100。

S 取截至 j 的 21 日累计变化、日变化均方根自然对数、expected。C 再加 5、63 日相同累计与风险、j 到 i 的价格变化、B、days。Sx、Cx 增添 error。price 只含 21 日变化与风险，raw_change 是 price 加 raw，equivalent 是 C 加 raw。U 为训练目标均值、hold 为零。总体标准差标准化岭 4，不惩罚截距。r1802/independent.csv 列 asset,version,delay,month,day,origin,end,n_train,expected,error,raw,truth,U,hold,S,C,Sx,Cx,price,raw_change,equivalent，日期按交易日 ISO、month 为 YYYY-MM。

按 day 的日历年聚类，对 Sx→S、Cx→C、Cx→U、Cx→hold、Cx→price、Cx→raw_change、raw_change→price、raw_change→hold、raw_change→U 的平方损失（右减左）作年块长 1、2 检验。这次不使用模拟。r1802/independent.csv 是独立程序唯一输出；检验由主程序从逐条对齐后的主表和独立表分别枚举。原 15 个资产和成分区间、11 个期限目标、2 版本、2 时点、9 个对照、2 块长，11880 倍校正，保留原稳定性和对手门槛。独立 agent 另报告对零与历史均值的误差改善，指出冲突。
