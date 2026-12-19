# Z2 第三仓相关性与尾部观察 v0.1.0

2022-02-01 至 2026-10-16，纽约共同收盘，含早期代理。按两仓保护后各自单位净值识别同跌，按正式组合日收益排序取最差 5%。每列为对应 ETF 自身收益，未加入 Z2 复利回测。

|资产|成本|与加密相关|与 V7 相关|与 Z2 相关|年化波动|两仓同跌均收益|尾部均收益|尾部上涨日|尾部均收益/日波动|前段尾部均收益|后段尾部均收益|
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|GLD|main|0.072|0.140|0.154|19.30%|-0.235%|-0.359%|27/60|-0.295|-0.081%|-0.466%|
|KMLM|main|-0.062|-0.112|-0.101|14.67%|+0.147%|+0.157%|32/60|+0.170|+0.201%|+0.158%|
|DBMF|main|0.015|0.098|0.100|12.12%|-0.066%|-0.237%|28/60|-0.311|-0.031%|-0.338%|
|DBC|main|0.064|0.044|0.065|19.32%|-0.108%|-0.183%|28/60|-0.150|-0.356%|-0.023%|
|VTIP|main|0.056|0.044|0.059|2.78%|-0.005%|+0.036%|33/60|+0.203|+0.051%|+0.022%|
|BIL|main|0.045|-0.005|0.026|0.25%|+0.016%|+0.017%|45/60|+1.077|+0.015%|+0.018%|
|GLD|stress|0.072|0.139|0.153|19.30%|-0.206%|-0.354%|27/60|-0.291|+0.001%|-0.466%|
|KMLM|stress|-0.061|-0.113|-0.102|14.67%|+0.166%|+0.154%|32/60|+0.167|+0.193%|+0.158%|
|DBMF|stress|0.015|0.097|0.100|12.12%|-0.054%|-0.247%|28/60|-0.323|-0.091%|-0.338%|
|DBC|stress|0.064|0.043|0.065|19.32%|-0.088%|-0.177%|29/60|-0.146|-0.370%|-0.023%|
|VTIP|stress|0.057|0.045|0.059|2.78%|-0.005%|+0.032%|32/60|+0.183|+0.061%|+0.022%|
|BIL|stress|0.045|0.001|0.029|0.28%|+0.015%|+0.018%|46/60|+0.996|+0.016%|+0.018%|

前后段按 2023-12-29 收盘划分，分别重新识别最差 5%。仅作候选筛查，未检验加入第三仓后的交易成本、调拨、杠杆或未来收益。

[复算代码](../../tools/soxs_template/z2_third_sleeve_screen.py) · [Z2 来源](../../data/local/soxs_template/research/z2-baseline-transfer-audit_20261219/README.md)

## 工作区独立净值文件 SHA-256

- standalone_full_main_gold.json  `764f35331616a4a7a4b382f11e64d1cfb93bcbac1d68ab59e1826aed9f5f42ce`
- standalone_full_main_kmlm.json  `148e36fe29cfbef13b9029db2e1586f8804dc29c4fbc1f86aaf32cd2af9b402e`
- standalone_full_main_dbmf.json  `bb31a891ba829f089e94f6cc29b52add943a4438238f8fa41d02e56f25aef205`
- standalone_full_main_commodities.json  `1d5bb1d79a3981a94c2fca0250ac987a22528d7c0519f6b1e0553559cf93e428`
- standalone_full_main_tips.json  `78b46ca66b22584d0fb03d87d2ea5260d0b3defdc4c97b70db98127e9c739904`
- standalone_full_main_bills.json  `43c5579f5cb037d6e4b1dc3ccf289dae292c317e68562213ec62805c4ddb38a7`
- standalone_full_stress_gold.json  `b9f5269d6f783efd33b00edd8380bbb99cbad6ab0eea92dadfdd06aeea973f03`
- standalone_full_stress_kmlm.json  `eb765d02d8d2737ba7e2e8f80b910c7aa8b3f82be59822ddbb43f5eb9d8a7cfa`
- standalone_full_stress_dbmf.json  `a56c9576eb6de352f99e59b5b8dd7be1b096fc3c70a05b47bc8104cd71070945`
- standalone_full_stress_commodities.json  `d6f29eb5a9dcbbc14ff1f98c77d64b407450ab684dc4eafab669c591a5a79cce`
- standalone_full_stress_tips.json  `0b01e959ba24ae423b1ed47d0c2a287ed203a80aea95bf32ce908daf5423d41d`
- standalone_full_stress_bills.json  `622e3c7f0682abbac4f8802cca2e6d6562a0adee5b1e895cad20847bf84081d4`
