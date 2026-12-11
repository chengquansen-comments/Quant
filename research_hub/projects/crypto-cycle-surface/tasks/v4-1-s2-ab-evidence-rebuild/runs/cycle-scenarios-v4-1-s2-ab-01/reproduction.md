# 复算

签出固定代码 2d20dfcf08cb2386e731f64eca6303f0b9d90261。采购预算 0。仅使用原研究主机已有 manifest、Parquet 和原始载荷，或授权持有其完全相同哈希的环境。Python 使用既有 DuckDB。复算不会调用数据端点。

    python -B -m research_hub.v41_s2ab H:/Quant <empty-output-dir> --code 2d20dfcf08cb2386e731f64eca6303f0b9d90261 --freeze 499c0a3d99bca4da07609be59ca44b07a1b53dd7

输出 bundle 下八文件。外层 row_trace.jsonl 含同版检查的时钟、版本、匹配标志及摘要。input_sha256.json 为本机路径与哈希，和 results.json 中市场载荷审计的汇总摘要核对。

GitHub 的 evidence.csv 用短记录避免复制历史行情。s 为现货日（同一行核验总量与主动量），f 为资金费，c 为链上日。record 为 base36，s、c 是 1970-01-01 的 UTC 日偏移，f 是自 1568073600000 UNIX 毫秒起的毫秒偏移。detail 是十六进制原因位掩码，对照 results.json 中市场载荷审计的 bitmask。一行一个版本，日期重复按抓取与版本次序，near 六行给出时钟及哈希字段，support 行依次是原点、分离标签、完整折。逐行设备级输入与总哈希可在持有本地冻结材料时复核。
