# 复算

从研究分支签出代码 629b9dfdd5de1ff97640042d39ebaff2de45747f 后准备 Python、DuckDB 和 Research Hub 依赖。只读使用已有 H:/Quant Data Center 及历史归档，在新的输出路径运行。

    python -B -m research_hub.v4_m0 H:/Quant <empty-output-dir> --code 629b9dfdd5de1ff97640042d39ebaff2de45747f

同一 manifest generation 和本地归档字节是重现前提。报告不携带本机原始数据库。若档案被更新，先按 results.json 所记的本地输入摘要核对，差异即说明是新盘点。公开证据用固定 Git blob 复核。应比对本次 input_hash、output_hash、CSV 和各输入 SHA-256。

CSV 的 public_version_rows_by_cutoff 表示保守日期版本有证据，不承诺每个原点通过新 schema；receipt_joined_rows_by_cutoff 是按现有批次收据匹配的档案行，不能当作那么多真实独立接收。clock_proximity_days 的窗口为15分钟，需核查原始接收证明才可升级。
