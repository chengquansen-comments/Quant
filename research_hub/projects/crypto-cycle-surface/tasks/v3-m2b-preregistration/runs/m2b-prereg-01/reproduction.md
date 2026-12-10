# 复算

签出 823bba88a36cda3a041d4b30fc716e49413ba45d，准备 Python、NumPy、jsonschema 与 IANA 时区数据。

    python -B -m research_hub.m2b <empty-output-dir> --code 823bba88a36cda3a041d4b30fc716e49413ba45d

在指定目录生成 bundle 及包外 asof-trace.json。逐日公开与严格 trace 的摘要记录在 results.json。使用冻结 Git blob；不调用数据供应商接口。