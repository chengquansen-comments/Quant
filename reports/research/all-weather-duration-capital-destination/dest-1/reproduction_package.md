# DEST-1 独立离线复现包

[下载 reproduce-dest1.zip](reproduce-dest1.zip) · [复算回执](reproduction_receipt.json) · [固定结果证据](./evidence_index.md)

SHA256 `48fa07ed463e3cf43084b1f2959ff86cc13eaef137d0edee69fdf2ac6f22abd7`。

常规 Git checkout 保留了 Stage 1R 历史依赖的 ZIP 封装。这个复现包已提取所需历史依赖，并装入冻结行情、归因输入和 DEST-1 源码，无需访问市场数据。解压后，使用 Python 3.11，安装包内 requirements-dest1.txt，并在该目录执行：

    python -m tools.market.all_weather_dest1
    python -m tools.market.all_weather_dest1_verify

空目录独立执行已核验 24/24 个结果文件的逐字节一致性。复算范围覆盖 HTML、数值账本、费用、风险配平、统计量及裁决。固定原始证据提交 `a04d29897a86bad67915e8706b3e608f88fd88d5`。
