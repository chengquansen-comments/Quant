# R613 · 跨地区季度版本覆盖

英国 [ONS ABMI](https://www.ons.gov.uk/economy/grossdomesticproductgdp/datasets/realtimedatabaseforukgdpabmi) 数据目录及 2026 年第三季初值和第二季国民账户工作簿直接请求均返回 403。实际改用[欧洲央行 RTD](https://data.ecb.europa.eu/data/datasets/rtd/data-information)，按 VALID_FROM 取同一发布时间拥有全部五个连续水平的最后一次完整替换，从该时点到季末有删除则不采用。保留有效的 A 和 E 字段，不在不同发布日期间拼接可能换基期的水平。日本以 1999Q1 为观察起点重取成功。

[季度时钟](calendar.csv)在 2001Q1–2026Q3，欧元区实际产出、日本实际产出、同源美国、欧元区价格分别有 86、69、20、76 个整版；未来三版连续的完整路径只有 57、55、0、47 条，尚未扣训练。[覆盖](coverage.csv)受同一时刻完整上报要求和欧元区统计定义变动影响。不能将缺少整版当作当时没有公布数据。[来源与指纹](inputs.json)
