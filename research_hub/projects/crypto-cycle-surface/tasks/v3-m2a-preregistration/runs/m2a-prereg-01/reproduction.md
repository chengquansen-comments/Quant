# 复算

签出代码 d904e40271afc9ddc4b3a0c2d0ba83d29790e7c1，使用 Python、NumPy、jsonschema 和 Quant 私库读权限。

    python -B -m research_hub.m2a reproduce <scratch-dir> --code d904e40271afc9ddc4b3a0c2d0ba83d29790e7c1

在空目标路径生成同名 checkpoint 和 bundle。原地恢复用 checkpoint/finish 两个子命令。原输入摘要来自 Git blob；不调用外部数据接口。对比 results.json 的两项 SHA-256。
