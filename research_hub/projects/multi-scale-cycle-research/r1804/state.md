# R1804 · 美国两次披露前的时间核验

[方案](../design1804.md) · [日历获取](../cal1804.py) · [原件地址](../chi1804.py) · [复算](../clock1804.py) · [冻结记录的指纹与时区](dates.json) · [对照](crosscheck.csv)。

[Chicago Fed](https://www.chicagofed.org/research/data/nfci/current-data)周报美东 12 月 16 日 08:30 对应上海 21:30。[美联储的月度日历](https://www.federalreserve.gov/newsevents/2026-december.htm)和 [G.17 日期](https://www.federalreserve.gov/releases/g17/)列示 09:15，对应上海 22:15。直接归档这两份联储网页时收到 403，日期经官方页面在线核对，不谎称已保存原始 HTML。不能以日历时刻当作已公开的证据。

上海 19:42 核对的[芝加哥联储原始表](https://api.data.chicagofed.org/NFCI/nfci-data-series-csv.csv)末周仍是 12 月 4 日。最新值、原基点和下一个滚动基点按三位小数与此前封存的 10 项对照全部相同。图中显示的两位小数不能恢复同等精度。当前无评分。原始目标和预测仍以 R1324、R1103、R1397、R1725 已封存文件为准。
