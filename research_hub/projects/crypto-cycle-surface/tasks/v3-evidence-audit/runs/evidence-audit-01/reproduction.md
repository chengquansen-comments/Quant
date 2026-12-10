# 复算

签出代码提交 6366f4f668868c00c0d0e44d3ed0a4834bc559b8，使用有 Quant 私有仓库读取权限的 Git。安装 research_hub/requirements.txt 和 NumPy 后在仓库根执行下列命令。

    python -B -m research_hub.pilot <empty-output-dir>

脚本从 Git 下载缺失的冻结对象，重算审计数据和两项证据摘要。比较输出包的 input_hash、output_hash 与已发布结果。
