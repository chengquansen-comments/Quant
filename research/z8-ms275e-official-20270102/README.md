# MS275E 唯一正式只读检阅

北京时间 2027-01-02，用户直接指定 **Z8.MS275E@0.1.0** 接替 MS185EM。手动默认和每日 05:20 共用[唯一选择](runbooks/official-portfolio-review.json)，主成本、原倍率 1.075。晋升时只改变选择，未执行接管、账户采集、交易、划拨或 SaaS 实例部署。旧账保留。

[独立登记](data/local/soxs_template/research_champions/MS275E-v0.1.0.json) · [检阅手册](runbooks/ms275e-official-review.md) · [规则摘录](policy.md) · [冻结研究](https://github.com/chengquansen-comments/Quant/blob/dffd2d980e821deadf35cf489b549f8fbc2f7d0f/research/z8-ms273-20270101/README.md)

## 核验

- 在正式选择切换前核实独立登记及临时选择。一次性替换后复核统一入口，手动和每日检阅均指向本版。上游与最新共同日均为纽约 2026-12-31。晋升时本版独立收据为零，目标查询已验证拒绝输出。接管及其后续核验另行办理。
- 历史执行规模 75,000 U，2021-05-03 至 2026-12-10 共 1,409 期，其中 1,300 个执行决策。主压两成本、正常与延迟一期合计四条路径与冻结结果一致。正常核对 79 个字段，延迟使用修订交接核对 9 个字段。[复现凭证](data/local/soxs_template/research_champions/ms275e-v0.1.0/parity.json)
- 量化验收维持未通过。32 项通过、29 项未通过、19 项证据不足。实际执行段累计家族八分块 PBO 为 32.86%，仍有等风险收益、事件集中和阶段稳定性问题。此前按 MS185EM 冻结的比较不改写。
- 统一选择和专用核验共 10 项测试通过。

## 复核方法

本目录为工作区增量存档，保留相对路径。下载整个目录后执行 `python -B verify.py` 可离线核对[文件摘要](manifest.json)、权限、手册及登记绑定。保留原始字节，避免换行转换。完整运行另依赖 Quant 本机的既有冻结模块、研究数据、上游时钟及指定 Python 环境。目录中没有账户快照、委托、实仓凭据或私有账本。

```powershell
python -B -m tools.soxs_template.z8_official_review verify
python -B -m unittest tools.soxs_template.test_z8_official_review tools.soxs_template.test_z8_ms275e_official
python -B -m tools.soxs_template.z8_ms275e_official replay
```

## 文件索引

- [data/local/soxs_template/research_champions/MS275E-v0.1.0.json](data/local/soxs_template/research_champions/MS275E-v0.1.0.json)
- [data/local/soxs_template/research_champions/active_ms275e.json](data/local/soxs_template/research_champions/active_ms275e.json)
- [data/local/soxs_template/research_champions/ms275e-v0.1.0/parity.json](data/local/soxs_template/research_champions/ms275e-v0.1.0/parity.json)
- [policy.md](policy.md)
- [runbooks/ms275e-official-review.md](runbooks/ms275e-official-review.md)
- [runbooks/official-portfolio-review.json](runbooks/official-portfolio-review.json)
- [runbooks/official-portfolio-review.md](runbooks/official-portfolio-review.md)
- [tools/soxs_template/test_z8_ms275e_official.py](tools/soxs_template/test_z8_ms275e_official.py)
- [tools/soxs_template/test_z8_official_review.py](tools/soxs_template/test_z8_official_review.py)
- [tools/soxs_template/z8_ms275e_official.py](tools/soxs_template/z8_ms275e_official.py)
- [tools/soxs_template/z8_ms275e_proof.py](tools/soxs_template/z8_ms275e_proof.py)
- [tools/soxs_template/z8_ms275e_review.py](tools/soxs_template/z8_ms275e_review.py)
- [tools/soxs_template/z8_official_review.py](tools/soxs_template/z8_official_review.py)
- [verify.py](verify.py)
