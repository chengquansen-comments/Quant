# 双侧固定 K 的各期对照与版本

主口径使用纯 K 买卖，只保留主成本历史可观察时点的杠杆都不高于 3 倍、账户净资产始终大于 0 的候选。各年度独立满仓重启。年化按自然时间，年度净收益含全部费用。

## 主口径与收益风险

|时期|上涨 K / 下跌 K|收益|持有收益|年化|回撤|Sharpe|平均倍数|峰值倍数|首次主动卖光|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
|最近十年|0.35 / 0.45|1985.47%|951.68%|35.49%|61.08%|0.841|1.281|2.97378|—|
|完整十年|0.04 / 0.11|2132.66%|1014.30%|36.42%|64.88%|0.862|1.375|2.99898|—|
|旧长窗|0.35 / 0.45|1952.10%|934.78%|35.55%|61.08%|0.841|1.283|2.97417|—|
|训练五年|-0.04 / 0.11|770.64%|348.55%|54.13%|57.34%|1.088|1.450|2.99261|—|
|2016|0.96 / 2.65|143.54%|38.34%|143.68%|20.49%|2.104|2.140|2.99988|—|
|2017|3.65 / 7.05|84.39%|39.79%|84.78%|16.06%|2.124|1.682|2.99825|—|
|2018|26.73 / 90.35|23.62%|-6.49%|23.49%|4.72%|1.392|0.066|2.99861|2018-03-27|
|2019|2.30 / 4.16|155.44%|62.42%|155.60%|22.76%|2.250|1.699|2.99727|—|
|2020|0.07 / 0.83|257.66%|52.72%|256.73%|49.02%|1.785|2.174|2.99924|—|
|2021|3.44 / 5.09|111.55%|44.09%|111.65%|19.61%|1.887|1.568|2.99920|—|
|2022|49.64 / 200.36|8.65%|-35.09%|8.68%|0.84%|1.793|0.027|1.73674|2022-01-18|
|2023|-1.30 / -0.80|125.82%|67.12%|126.45%|40.67%|1.745|1.996|2.99506|—|
|2024|12.06 / 20.13|74.35%|12.92%|73.63%|9.30%|1.996|0.620|2.99712|—|
|2025|0.29 / 1.12|137.77%|40.74%|137.91%|49.53%|1.411|1.892|2.99404|—|
|2026 部分|-3.37 / -4.26|72.22%|28.47%|78.10%|30.28%|1.256|0.839|2.99966|—|

## 风险、恢复与资金

|时期|期末美元|费用美元|利息美元|年换手倍数|Sortino|Calmar|日 CVaR95|最长水下日|10% / 20% 穿越|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|最近十年|2,085,470|18,073|112,454|2.150|1.270|0.581|7.32%|365|50 / 41|
|完整十年|2,232,660|2,689|158,421|0.390|1.304|0.561|7.14%|386|54 / 41|
|旧长窗|2,052,099|17,779|110,678|2.160|1.269|0.582|7.34%|365|50 / 42|
|训练五年|870,644|520|37,391|0.367|1.611|0.944|7.58%|257|34 / 15|
|2016|243,536|1,274|8,782|9.081|3.212|7.014|6.79%|39|12 / 2|
|2017|184,388|2,513|5,165|17.768|3.186|5.280|4.63%|28|3 / 0|
|2018|123,616|1,758|107|15.580|5.422|4.973|0.73%|9|0 / 0|
|2019|255,439|2,510|6,098|16.590|3.672|6.836|5.96%|46|8 / 1|
|2020|357,658|592|10,999|4.463|2.805|5.237|13.75%|46|11 / 7|
|2021|211,545|3,139|4,224|22.642|2.988|5.693|5.77%|38|8 / 0|
|2022|108,647|570|19|5.476|7.289|10.308|0.15%|241|0 / 0|
|2023|225,822|1,055|7,460|7.230|2.829|3.109|6.74%|91|6 / 4|
|2024|174,354|5,808|670|40.815|4.189|7.918|3.18%|15|0 / 0|
|2025|237,771|723|7,026|5.280|2.460|2.785|11.05%|75|7 / 6|
|2026 部分|172,220|3,248|1,804|20.859|1.785|2.579|9.45%|132|6 / 3|

## 额外约束的敏感性

压力情景为年融资 8%、单边 30 bp。两种费用均合规的组合按主成本净终值排名。全程持有要求每个收盘均有正数份额。

|时期|主参数压力首次超限|两费合规 K|主收益|压力收益|全程保有份额 K|全程保有份额收益|
|---|---|---:|---:|---:|---:|---:|
|最近十年|2025-04-04|0.32 / 0.41|1835.53%|1731.27%|0.35 / 0.45|1985.47%|
|完整十年|2025-04-04|0.02 / 0.08|1930.94%|1833.04%|0.04 / 0.11|2132.66%|
|旧长窗|2025-04-04|0.32 / 0.41|1804.66%|1702.06%|0.35 / 0.45|1952.10%|
|训练五年|2020-03-18|0.03 / 0.18|731.59%|708.49%|-0.04 / 0.11|770.64%|
|2016|2016-06-28|1.03 / 2.69|138.47%|130.72%|0.96 / 2.65|143.54%|
|2017|2017-08-22|3.80 / 7.22|82.33%|74.26%|3.65 / 7.05|84.39%|
|2018|2018-02-06|26.75 / 90.35|23.30%|19.77%|14.38 / 19.65|22.38%|
|2019|2019-10-09|1.25 / 2.67|150.82%|143.56%|2.30 / 4.16|155.44%|
|2020|2020-09-24|0.13 / 0.88|250.91%|243.07%|0.07 / 0.83|257.66%|
|2021|2021-10-05|3.21 / 4.74|107.20%|98.76%|3.44 / 5.09|111.55%|
|2022|—|49.64 / 200.36|8.65%|7.50%|5.76 / 5.67|-1.28%|
|2023|2023-10-25|-0.96 / -0.43|122.93%|117.45%|-1.30 / -0.80|125.82%|
|2024|2024-08-08|12.08 / 20.12|72.04%|60.49%|12.06 / 20.13|74.35%|
|2025|2025-11-21|0.33 / 1.15|135.66%|129.95%|0.29 / 1.12|137.77%|
|2026 部分|2026-06-05|-3.36 / -4.28|71.78%|64.39%|-3.37 / -4.26|72.22%|

## 只在开盘压回上限，允许日内漂移

开盘时强制满足 3 倍上限会引入额外风险减仓。收盘可能因行情再次超过上限。对照组只限制买入，未主动压回被动超限，表内触零数属于该对照组。

|时期|开盘硬限仓 K|净收益|年化|最大回撤|峰值收盘倍数|收盘超限日|开盘强制减仓日|只限买入触零数 / 测试数|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|最近十年|6.36 / 135.74|4403.33%|46.33%|86.04%|3.701|523|365|42539 / 177540|
|完整十年|5.91 / 36.45|9322.47%|57.54%|85.13%|3.378|404|302|42129 / 173230|
|旧长窗|6.36 / 135.74|4182.52%|45.97%|86.04%|3.701|519|364|42561 / 177305|
|训练五年|10.18 / 160.93|3444.79%|104.08%|63.41%|3.351|227|163|41675 / 175991|
|2016|-46.83 / -0.94|170.01%|170.20%|25.94%|3.337|102|80|0 / 172102|
|2017|0.36 / 232.06|124.82%|125.45%|28.17%|3.296|65|59|0 / 173389|
|2018|27.00 / 108.49|26.27%|26.13%|4.98%|2.965|0|0|0 / 168579|
|2019|0.00 / 46.85|250.01%|250.31%|46.40%|3.209|67|57|0 / 170463|
|2020|10.19 / 169.50|414.94%|413.21%|61.16%|3.295|38|31|39998 / 173806|
|2021|11.54 / 34.95|123.87%|124.00%|28.35%|3.312|19|13|0 / 172836|
|2022|13.15 / 18.48|27.73%|27.83%|36.85%|3.263|4|2|41157 / 168783|
|2023|-1.09 / 192.62|227.74%|229.07%|48.72%|3.183|91|88|0 / 174334|
|2024|15.90 / 1026.70|131.33%|129.88%|37.18%|3.280|30|17|0 / 172242|
|2025|-0.73 / 0.36|162.09%|162.26%|52.42%|3.293|12|11|39526 / 171869|
|2026 部分|-19.33 / -8.58|257.91%|287.24%|42.37%|3.234|20|9|42226 / 175522|

## 市场状态

|时期|市场年化波动|上行半波动|下行半波动|上下比|T|ER|收益自相关|
|---|---:|---:|---:|---:|---:|---:|---:|
|最近十年|36.32%|25.44%|25.95%|0.981|0.041|0.058|-0.128|
|完整十年|32.74%|23.14%|23.19%|0.998|0.046|0.065|-0.132|
|旧长窗|36.40%|25.50%|26.01%|0.981|0.041|0.057|-0.128|
|训练五年|29.60%|20.61%|21.31%|0.967|0.064|0.094|-0.199|
|2016|22.45%|15.82%|16.00%|0.989|0.091|0.126|0.024|
|2017|17.46%|12.19%|12.64%|0.964|0.121|0.161|-0.133|
|2018|28.00%|18.28%|21.14%|0.865|-0.015|0.020|-0.047|
|2019|26.09%|19.79%|17.19%|1.152|0.117|0.154|-0.061|
|2020|45.89%|31.55%|33.31%|0.947|0.058|0.086|-0.366|
|2021|30.01%|21.90%|20.55%|1.066|0.077|0.101|-0.185|
|2022|43.38%|29.62%|31.69%|0.935|-0.063|0.078|-0.041|
|2023|28.28%|22.74%|17.04%|1.334|0.115|0.148|0.014|
|2024|34.77%|23.68%|25.38%|0.933|0.022|0.029|-0.092|
|2025|39.36%|28.29%|27.34%|1.035|0.055|0.083|-0.145|
|2026 部分|56.10%|37.95%|41.19%|0.922|0.030|0.040|-0.085|

## 版本注册

版本在回测前由分支和两项带符号、保留到百分位的 K 参数确定。strict 为开盘强制压回 3 倍，buys 为只限制开仓、加仓的纯 K 规则，观察上限筛选复用 buys 同一份额路径。所有场景和窗口使用同一 ID。

- SOXX 调仓与对照 SOXX-M3-PREV-OBS@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-PREV@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+0.12@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+0.18@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+0.71@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+0.97@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+1.34@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+1026.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+108.49@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+132.60@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+154.58@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+169.50@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+202.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+21.92@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+225.55@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+272.51@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+3.48@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+31.20@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+32.20@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+47.62@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D+473.73@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.00-D-8.58@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.02-D+0.08@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.03-D+0.18@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.04-D+0.10@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.04-D+0.11@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.04-D+0.12@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.04-D+0.20@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.07-D+0.83@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.13-D+0.88@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.29-D+1.12@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.32-D+0.41@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.33-D+0.45@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.33-D+1.15@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.35-D+0.43@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.35-D+0.45@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.35-D+0.47@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.37-D+0.45@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.40-D+2.30@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.48-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+0.96-D+2.65@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+1.03-D+2.69@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+1.25-D+2.67@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+10.16-D+146.11@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+10.17-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+10.17-D+154.58@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+10.19-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+10.19-D+169.50@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+10.20-D+171.46@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+10.46-D+12.79@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+11.89-D+20.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+12.06-D+20.13@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+12.08-D+20.12@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+12.43-D+15.27@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+12.93-D+81642.96@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+14.26-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+14.26-D+21.92@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+14.38-D+19.65@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+14.39-D+19.71@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+14.70-D+23.14@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+15.49-D+144.69@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+15.90-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+15.90-D+1026.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+15.90-D+1027.24@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+2.30-D+4.16@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+26.73-D+90.35@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+26.75-D+90.35@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+27.00-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+27.00-D+108.49@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+3.21-D+4.74@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+3.44-D+5.09@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+3.65-D+7.05@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+3.78-D+10.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+3.80-D+7.22@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+49.64-D+200.36@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+5.76-D+5.67@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+5.98-D+32.36@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+6.10-D+38.41@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+6.20-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+6.20-D+47.62@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+6.30-D+74.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+6.34-D+96.80@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+6.35-D+115.54@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+6.37-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+6.37-D+132.60@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+6.96-D+10.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+7.93-D+40.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+8.36-D+9.99@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+8.39-D+40.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U+8.85-D+10.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-0.04-D+0.11@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-0.96-D-0.43@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-1.12-D+0.13@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-1.14-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-1.14-D+0.12@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-1.30-D-0.80@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-10.00-D+10.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-10.00-D-7.68@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-19.33-D-8.58@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-2.15-D+5.63@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-2.19-D+2.12@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-21.85-D-8.58@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-3.23-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-3.23-D+31.20@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-3.36-D-4.28@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-3.37-D-4.26@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-38.54-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-4.02-D+33.96@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-40.00-D+40.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-5.66-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-5.66-D+473.73@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-538.94-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-538.94-D-8.58@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-6.59-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-6.59-D+225.55@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-77.91-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-77.91-D+1.34@1.0.0
- SOXX 调仓与对照 SOXX-M3-buys-U-9.51-D-7.23@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-MATCH-2016@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-MATCH-2017@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-MATCH-2018@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-MATCH-2019@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-MATCH-2020@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-MATCH-2021@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-MATCH-2022@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-MATCH-2023@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-MATCH-2024@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-MATCH-2025@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-MATCH-2026@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-MATCH-aligned@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-MATCH-full10@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-MATCH-trailing10@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-MATCH-train@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-PREV@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+0.36@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+0.94@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+1026.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+108.49@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+135.74@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+160.93@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+169.50@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+18.48@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+192.62@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+232.06@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+3.23@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+34.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+36.45@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+40.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+44.51@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+46.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+46.85@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+47.32@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+49.19@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D+77.58@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D-0.94@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.00-D-8.58@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.31-D+0.41@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.34-D+220.46@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.34-D+229.74@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.34-D+232.06@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.34-D+234.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.34-D+243.66@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.36-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.36-D+220.46@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.36-D+229.74@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.36-D+232.06@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.36-D+234.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.36-D+243.66@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.38-D+220.46@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.38-D+229.74@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.38-D+232.06@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.38-D+234.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.38-D+243.66@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+0.43-D+40.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.08-D+152.88@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.08-D+159.32@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.08-D+160.93@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.08-D+162.54@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.08-D+168.98@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.09-D+161.03@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.09-D+167.81@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.09-D+169.50@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.09-D+171.19@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.09-D+177.97@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.16-D+146.11@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.18-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.18-D+152.88@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.18-D+159.32@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.18-D+160.93@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.18-D+162.54@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.18-D+168.98@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.19-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.19-D+161.03@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.19-D+167.81@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.19-D+169.50@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.19-D+171.19@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.19-D+177.97@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.20-D+171.46@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.28-D+152.88@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.28-D+159.32@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.28-D+160.93@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.28-D+162.54@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.28-D+168.98@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.29-D+161.03@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.29-D+167.81@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.29-D+169.50@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.29-D+171.19@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.29-D+177.97@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.46-D+12.79@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.69-D+152.88@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.69-D+159.32@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.69-D+160.93@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.69-D+162.54@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.69-D+168.98@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.70-D+161.03@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.70-D+167.81@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.70-D+169.50@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.70-D+171.19@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.70-D+177.97@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.96-D+33.20@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.96-D+34.60@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.96-D+34.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.96-D+35.30@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+10.96-D+36.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.42-D+33.20@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.42-D+34.60@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.42-D+34.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.42-D+35.30@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.42-D+36.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.54-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.54-D+33.20@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.54-D+34.60@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.54-D+34.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.54-D+35.30@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.54-D+36.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.66-D+33.20@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.66-D+34.60@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.66-D+34.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.66-D+35.30@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.66-D+36.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+11.89-D+20.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+12.12-D+33.20@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+12.12-D+34.60@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+12.12-D+34.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+12.12-D+35.30@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+12.12-D+36.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+12.43-D+15.27@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+12.49-D+17.56@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+12.49-D+18.30@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+12.49-D+18.48@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+12.49-D+18.66@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+12.49-D+19.40@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+12.93-D+86819.25@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.02-D+17.56@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.02-D+18.30@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.02-D+18.48@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.02-D+18.66@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.02-D+19.40@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.15-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.15-D+17.56@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.15-D+18.30@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.15-D+18.48@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.15-D+18.66@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.15-D+19.40@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.28-D+17.56@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.28-D+18.30@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.28-D+18.48@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.28-D+18.66@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.28-D+19.40@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.81-D+17.56@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.81-D+18.30@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.81-D+18.48@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.81-D+18.66@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+13.81-D+19.40@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+14.39-D+19.71@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+14.70-D+23.14@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.11-D+1016.43@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.11-D+1026.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.11-D+1036.97@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.11-D+1078.04@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.11-D+975.37@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.49-D+144.69@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.74-D+1016.43@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.74-D+1026.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.74-D+1036.97@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.74-D+1078.04@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.74-D+975.37@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.90-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.90-D+1016.43@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.90-D+1026.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.90-D+1027.24@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.90-D+1036.97@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.90-D+1078.04@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+15.90-D+975.37@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+16.06-D+1016.43@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+16.06-D+1026.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+16.06-D+1036.97@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+16.06-D+1078.04@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+16.06-D+975.37@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+16.70-D+1016.43@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+16.70-D+1026.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+16.70-D+1036.97@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+16.70-D+1078.04@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+16.70-D+975.37@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+2.13-D+3.62@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+25.65-D+103.07@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+25.65-D+107.41@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+25.65-D+108.49@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+25.65-D+109.57@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+25.65-D+113.91@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+26.73-D+103.07@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+26.73-D+107.41@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+26.73-D+108.49@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+26.73-D+109.57@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+26.73-D+113.91@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+27.00-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+27.00-D+103.07@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+27.00-D+107.41@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+27.00-D+108.49@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+27.00-D+109.57@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+27.00-D+113.91@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+27.27-D+103.07@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+27.27-D+107.41@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+27.27-D+108.49@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+27.27-D+109.57@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+27.27-D+113.91@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+28.35-D+103.07@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+28.35-D+107.41@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+28.35-D+108.49@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+28.35-D+109.57@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+28.35-D+113.91@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+3.73-D+10.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+3.79-D+10.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.61-D+34.63@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.61-D+36.09@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.61-D+36.45@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.61-D+36.81@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.61-D+38.27@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.75-D+30.99@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.85-D+34.63@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.85-D+36.09@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.85-D+36.45@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.85-D+36.81@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.85-D+38.27@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.91-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.91-D+34.63@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.91-D+36.09@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.91-D+36.45@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.91-D+36.81@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.91-D+38.27@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.97-D+34.63@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.97-D+36.09@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.97-D+36.45@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.97-D+36.81@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+5.97-D+38.27@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.04-D+128.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.04-D+134.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.04-D+135.74@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.04-D+137.10@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.04-D+142.53@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.21-D+34.63@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.21-D+36.09@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.21-D+36.45@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.21-D+36.81@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.21-D+38.27@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.29-D+21.01@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.30-D+128.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.30-D+134.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.30-D+135.74@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.30-D+137.10@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.30-D+142.53@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.30-D+74.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.34-D+96.80@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.35-D+115.54@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.36-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.36-D+128.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.36-D+134.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.36-D+135.74@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.36-D+137.10@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.36-D+142.53@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.42-D+128.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.42-D+134.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.42-D+135.74@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.42-D+137.10@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.42-D+142.53@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.68-D+128.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.68-D+134.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.68-D+135.74@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.68-D+137.10@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.68-D+142.53@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+6.96-D+10.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+8.36-D+9.99@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+8.39-D+40.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+8.85-D+10.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+9.67-D+152.88@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+9.67-D+159.32@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+9.67-D+160.93@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+9.67-D+162.54@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+9.67-D+168.98@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+9.68-D+161.03@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+9.68-D+167.81@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+9.68-D+169.50@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+9.68-D+171.19@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U+9.68-D+177.97@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.18-D+0.70@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.69-D+0.34@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.69-D+0.36@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.69-D+0.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.72-D+0.34@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.72-D+0.36@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.72-D+0.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.73-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.73-D+0.34@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.73-D+0.36@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.73-D+0.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.74-D+0.34@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.74-D+0.36@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.74-D+0.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.77-D+0.34@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.77-D+0.36@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-0.77-D+0.38@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.04-D+182.99@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.04-D+190.69@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.04-D+192.62@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.04-D+194.55@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.04-D+202.25@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.08-D+182.99@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.08-D+190.69@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.08-D+192.62@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.08-D+194.55@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.08-D+202.25@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.09-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.09-D+182.99@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.09-D+190.69@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.09-D+192.62@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.09-D+194.55@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.09-D+202.25@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.10-D+182.99@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.10-D+190.69@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.10-D+192.62@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.10-D+194.55@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.10-D+202.25@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.14-D+182.99@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.14-D+190.69@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.14-D+192.62@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.14-D+194.55@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-1.14-D+202.25@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-10.00-D+10.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-10.00-D-7.64@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-18.36-D-8.15@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-18.36-D-8.49@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-18.36-D-8.58@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-18.36-D-8.67@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-18.36-D-9.01@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.14-D-8.15@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.14-D-8.49@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.14-D-8.58@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.14-D-8.67@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.14-D-9.01@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.33-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.33-D-8.15@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.33-D-8.49@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.33-D-8.58@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.33-D-8.67@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.33-D-9.01@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.52-D-8.15@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.52-D-8.49@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.52-D-8.58@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.52-D-8.67@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-19.52-D-9.01@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-20.30-D-8.15@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-20.30-D-8.49@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-20.30-D-8.58@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-20.30-D-8.67@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-20.30-D-9.01@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-21.85-D-8.58@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-3.11-D+1.68@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-40.00-D+40.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-40.00-D-0.74@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-44.49-D-0.89@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-44.49-D-0.93@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-44.49-D-0.94@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-44.49-D-0.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-44.49-D-0.99@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-46.36-D-0.89@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-46.36-D-0.93@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-46.36-D-0.94@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-46.36-D-0.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-46.36-D-0.99@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-46.83-D+0.00@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-46.83-D-0.89@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-46.83-D-0.93@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-46.83-D-0.94@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-46.83-D-0.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-46.83-D-0.99@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-47.30-D-0.89@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-47.30-D-0.93@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-47.30-D-0.94@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-47.30-D-0.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-47.30-D-0.99@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-49.17-D-0.89@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-49.17-D-0.93@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-49.17-D-0.94@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-49.17-D-0.95@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-49.17-D-0.99@1.0.0
- SOXX 调仓与对照 SOXX-M3-strict-U-9.73-D-7.23@1.0.0