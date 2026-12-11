# 复算

签出代码 790cbb8b9b201891aa09b1cb068f3720dffb3a1a、准备 Python、DuckDB、Research Hub 依赖。以原冻结本机归档运行

    python -B -m research_hub.v41_s0 H:/Quant <empty-output-dir> --code 790cbb8b9b201891aa09b1cb068f3720dffb3a1a

脚本逐项对照本地宏观源与 M1 哈希。evidence.csv 的 full_event_json 列含每一事件的完整结构化记录，包含成员、可见时点与事后标签。