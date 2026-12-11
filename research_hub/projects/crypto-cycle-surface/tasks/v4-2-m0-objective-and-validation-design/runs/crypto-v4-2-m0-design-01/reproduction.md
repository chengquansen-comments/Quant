# 复核

签出 d56fa61efce89e3ad1a3276face5c02665184c06。使用冻结的本地引用哈希与 Git 文件生成证据包。

    python -B -m research_hub.v42_m0_design pack <empty-output-dir> --code d56fa61efce89e3ad1a3276face5c02665184c06

如需在资产所在本机只读核对 Z2 研究登记与三个设计文档，可另行生成同结构元数据。对比源文件哈希和研究版本。

    python -B -m research_hub.v42_m0_design capture H:/Quant <new-capture.json>

复核包验证任务与目标版本、五条假设、覆盖级别、六类基线和证据链接。执行器只生成验证方案和八文件，不运行市场模拟。
