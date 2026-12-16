# R1291 · 首次反向的预报未通过确认

[冻结规则](../freeze1291.md) · [主结果](results.json) · [删项及近期](controls.csv) · [主程序](../validate1291.py) · [独立程序](../review1291.py) · [主路径](main.csv) · [独立路径](independent.csv) · [主检验](tests.csv) · [独立检验](independent_tests.csv) · [逐行对账](pairs.json)。

独立 Agent 从上游表和 [Federal Reserve Bank of Cleveland · Inflation Nowcasting](https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting) 档（CC BY 4.0，衍生统计）重建 1,140 条历史预测。公告日、估计日、训练数、标签一致，最大数值差不超过 5.7×10⁻¹²，96 个原始 p 值完全相同。八组在两个块长下均只通过 4/12 项多重校正，分别胜过历史发生率及固定 50%，没有一组通过全部对手。八项均 REJECTED。

总体 CPI 在月末的 74 次预测，Brier 比同样使用经验误差的 12 个月中位数低 30.45%，剔除两个最有利月份后低 22.99%，但没有通过校正。核心 CPI 月末的 69 次只低 5.90%，删去两个有利月份后高 0.52%，2022 年以后也落后。既不能把四个时点当作独立发现，也没有证据将其单独用作投资信号。
