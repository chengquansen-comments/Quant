# Z3.V18-u50@0.1.0 正式只读挂单参考

北京时间 2026-12-23 08:10，用户直接指定 V18 为 Z3.73-20 组合的加密挂单参考。后续检阅只生成一笔净数量，同时显示正式 V18、旧参考价和 Z3.84 影子报价。持仓目标、V7、Z2 独立检阅和历史对账保持原样。新规则从后续新计划开始，旧单不回填、不撤改。没有交易授权或自动委托。

- [活动报价指针](data/local/soxs_template/research_champions/active_z3_review_execution.json) 和 [带证据的版本登记](data/local/soxs_template/research_champions/Z3.V18-u50-v0.1.0.json)
- [检阅入口](tools/soxs_template/z3_execution_v18.py) 和 [本地测试](tools/soxs_template/test_z3_execution_v18.py)
- [V18 检阅流程](runbooks/z3-execution-v18.md)、[影子对账](runbooks/z3-shadow84.md) 和 [工作区新增规则原文](V18-rules.md)
- [完整历史研究](Z3-priority.md)、[首次建仓分解](Z3-V18.md)、[挂单期限](Z3-V29.md)
- [离线校验](verify_v18_registration.py) 和 [文件摘要](manifest.json)

## 验收记录

保留 z2-robustness@1.0.0 历史未通过。最大回撤限制及压力成本下一轮延迟不通过。PBO、DSR 与独立前瞻证据不足。真实检阅沿用 UTC 20:00 的标记价锚和实时盘口，历史回测采用纽约共同收盘、成交价及被动盘口代理。不得重标记为已通过统计验收。

在原项目中执行 `python -B -m tools.soxs_template.z3_execution_v18 verify` 复核。12 项只读报价与影子测试通过，go list 和 go test 通过。本次只迁移只读执行参考，无 Go 模板、SaaS 服务、交易代理或自动化部署。私有账户、请求、盘口与成交对账不入库。
