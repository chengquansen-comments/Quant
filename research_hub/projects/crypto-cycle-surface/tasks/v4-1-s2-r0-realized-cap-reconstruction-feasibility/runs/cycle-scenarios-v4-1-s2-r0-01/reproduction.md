# 复算

签出代码 0fe6af620f60e47a28d93ef725ac18786a0abb75。验证合成协议来自起跑前固定提交 82bf4a8a48cf04652162c05b0cca3fbe876a4fb6。用 Windows 运行以下命令，需支持嵌套 Job Object。原型先施加每进程 CPU 和内存硬上限、单进程限制与无网络审计钩子，再运行合成输入。资源的实际测量写控制台，生成的簿记内容可逐字节复跑。

    python -B -m research_hub.v41_s2r0_model research_hub/v41_s2r0_synthetic.json <trace.json>
    python -B -m research_hub.v41_s2r0 H:/Quant <trace.json> <empty-output-dir> --code 0fe6af620f60e47a28d93ef725ac18786a0abb75 --freeze 82bf4a8a48cf04652162c05b0cca3fbe876a4fb6

H:/Quant 路径中的本地能力盘点文件按 evidence.csv 原字节哈希校验；报告生成只读这些文件、已有 Git 对象和合成证据。所有生产系统与链节点操作均不需要。
