# R367 · 点位标签与真实发布日期

克利夫兰联储[月度历史数据](https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_month.json?sc_lang=en)在图表类别序列中插入 CPI 与 PCE 事件文字。将数组下标直接对齐会把 117 个实际值都提前。按每个数据点的日期与 R156 BLS 原始公告逐份检查，117 次均能匹配。2025 年 10 月没有正式 CPI，随后 11 月为特殊跨月情况，保守剔除。116 次保留两种月率、上期估计和更早对照。并未将近端下载当作实时可得证据。
