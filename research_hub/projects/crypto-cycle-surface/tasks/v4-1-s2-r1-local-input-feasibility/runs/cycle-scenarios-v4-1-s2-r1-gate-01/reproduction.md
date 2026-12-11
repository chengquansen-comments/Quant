# 复算

签出 66773ae8fcc5096a980501d5b6de2eb5ef920e57。由已冻结的本机盘点快照生成同样证据包。

    python -B -m research_hub.v41_s2r1_gate pack <empty-output-dir> --code 66773ae8fcc5096a980501d5b6de2eb5ef920e57

若用户授权在同一台 Windows 主机重查实时状态，可在隔离输出路径用以下命令另生成盘点快照。新盘点的时间、 RAM 和磁盘可用值可能与原时点不同。

    python -B -m research_hub.v41_s2r1_gate capture H:/Quant <new-snapshot.json>

盘点记录 CPU 注册表字段、逻辑核、物理内存及本地盘字节数。只读取已知路径元数据与特定小型研究组件，不接触钱包、远程目录或实际交易内容。
