# JYP06 与 Z3 并列正式只读登记

用户于 2026-12-28 直接指定 `Z8.JYP06@0.1.0`。与 `Z3.73-20@0.1.0` 同级，各自按完整账户独立检阅。未开委托，未分割本金。J01 的默认检阅与 JYP01 独立研究观察保留。

| 项目 | 记录 |
|---|---|
| 并列登记 | [两份正式指针及哈希](data/local/soxs_template/research_champions/active_parallel_reviews.json) |
| JYP06 | [生效指针](data/local/soxs_template/research_champions/active_jyp06.json) · [正式版本与未过项](data/local/soxs_template/research_champions/JYP06-v0.1.0.json) |
| Z3 | [原指针](data/local/soxs_template/research_champions/active_z3.json) · [原正式版本](data/local/soxs_template/research_champions/Z3.73-20-v0.1.0.json) |
| 检阅 | [操作手册与输入边界](runbooks/jyp06-official-review.md) · [本次根约束及设计增量](JYP06-guidance.patch) |
| 证据 | [复算存证](data/local/soxs_template/research_champions/JYP06-replay-v0.1.0.json) · [登记时的核验](JYP06-validation.json) · [原研究](Z8-JYP05-10.md) · [门槛表](data/local/soxs_template/research/z8-jyp-lock-review_20261228/gates.csv) |
| 实现 | [正式入口](tools/soxs_template/z8_jyp06_official.py) · [独立账户检阅](tools/soxs_template/z8_jyp06_review.py) · [原引擎复算](tools/soxs_template/z8_jyp06_replay.py) |
| 复核 | [测试](tools/soxs_template/test_z8_jyp06_official.py) · [逐日一致性](tools/soxs_template/z8_jyp06_parity.py) · [离线校验](verify_jyp06_registration.py) · [本次交付文件清单](JYP06-manifest.json) |

## 检阅边界

登记时 Z3 最新纽约收盘为 2026-12-24。JYP06 首次可检阅的收盘为纽约 2026-12-28，北京时间 2026-12-29 05:00，尚无独立账户记录。只有当期完整的本版分配信号、实际仓龄、库存、在途和衔接状态齐备后才可核验目标。输入包需单独接入，未开启自动采集。不能用历史回测或原 J01 账户目标补缺。没有发布 SaaS 交易模板。

## 本次验证

使用冻结模型复算 14 条路径，历史结果截至 2026-12-10。在正常、换仓阻塞和加密减仓半量三个情景中，从仓龄前的输入边界核对 3,900 组主成本双核心目标和压力。13 项登记与检阅测试通过，Go 包枚举和测试通过。冻结计算复现与量化资格分别记录。原 86 条局部路径八块 PBO 为 70%，JYP06 前三正贡献占主压 61.85%／63.33%，没有独立前瞻收益。

离线核对需保留原始 Git 字节和本目录已有的研究证据，在本目录运行 `python -B verify_jyp06_registration.py`。完整模型重放需原 Quant 工作区及本地冻结缓存。交付中不含实仓、委托、账户快照或密钥。
