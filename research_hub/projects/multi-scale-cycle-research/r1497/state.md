# R1497 · 欧元区需求调查独立确认

[方案](../freeze1497.md) · [主计算](../validate1497.py) · [独立计算](../review1497.py) · [原值对照](main_inputs.csv) · [独立提取](independent_inputs.csv) · [主路径](main.csv) · [独立路径](independent.csv) · [主检验](tests.csv) · [独立检验](independent_tests.csv) · [核对](pairs.json) · [稳健性](stability.csv) · [判定](results.json)。

独立 Agent 核对 95 份报告、33 份附件，独立提取的 380 个问卷数值完全一致。65 次逐期估计的训练数量和时间一致，最大差小于 7.3×10⁻¹¹。32 个原始 p 值一致。按 64 项多重校正只有与训练均值比较、8 季度为块的 2 项通过。

已在确认前指定的对照是本期实际值与已成熟偏差校正预期的等权平均。简单与复杂回归加入预期后，均方误差相对各自原模型减少 28.25%、22.10%，但比这个等权对照高 12.71%、16.09%。裁决 REJECTED。
