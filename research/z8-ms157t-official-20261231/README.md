# MS157T 独立正式只读登记

2026-12-31 用户直接指定 `Z8.MS157T@0.1.0`。双核心基础倍率 1.075，采用主成本和半导体首次分步增强。保留 MS129E 的三仓资金规则。原版双成本回放逐字段复核一致。本次未替换已有策略、每日定时检阅、默认组合或三仓研究基准，未发起接管或委托。

[检阅手册](runbooks/ms157t-official-review.md) · [正式登记指针](data/local/soxs_template/research_champions/active_ms157t.json) · [完整规则与校验摘要](data/local/soxs_template/research_champions/MS157T-v0.1.0.json) · [历史复核](https://github.com/chengquansen-comments/Quant/blob/b879e15c4e51c7b44438bc3d173d4b40d30051d3/research/z8-ms158-20261231/README.md)

历史验收结论保持未通过。44 项检查中 34 项通过、6 项未通过、4 项证据不足。保留事件集中、撤最佳段后落后、后段过拟合及极端压力仍有缺口的证据。独立衔接另行核对，未齐不得输出组合目标。没有发布私人对账记录。

在此目录运行 `python -B verify.py` 可离线验证文件及只读身份。完整验证依赖 Quant 项目原环境、冻结资料和已核对的上游。按手册在主目录运行 `python -B -m tools.soxs_template.z8_ms157t_official verify`。本目录保留本次增量，根约束和设计文档改动见 review.patch。

## 文件

- [data/local/soxs_template/research_champions/MS157T-v0.1.0.json](data/local/soxs_template/research_champions/MS157T-v0.1.0.json)
- [data/local/soxs_template/research_champions/active_ms157t.json](data/local/soxs_template/research_champions/active_ms157t.json)
- [data/local/soxs_template/research_champions/ms157t-v0.1.0/parity.json](data/local/soxs_template/research_champions/ms157t-v0.1.0/parity.json)
- [review.patch](review.patch)
- [runbooks/ms157t-official-review.md](runbooks/ms157t-official-review.md)
- [tools/soxs_template/test_z8_ms157t_official.py](tools/soxs_template/test_z8_ms157t_official.py)
- [tools/soxs_template/z8_ms157t_official.py](tools/soxs_template/z8_ms157t_official.py)
- [tools/soxs_template/z8_ms157t_proof.py](tools/soxs_template/z8_ms157t_proof.py)
- [tools/soxs_template/z8_ms157t_review.py](tools/soxs_template/z8_ms157t_review.py)
- [verify.py](verify.py)
- [manifest.json](manifest.json)
