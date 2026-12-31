# MS185EM 独立正式只读登记

2026-12-31 用户直接指定 `Z8.MS185EM@0.1.0` 晋升。仓位检阅已确认收悉。使用主成本和原倍率 1.075，按本版相邻收盘及双核心在途核验。保持 MS157T 每日接管、J01 默认组合指针、其他登记和研究基准不变。没有启动交易、账户接管或实例。

- [正式登记](data/local/soxs_template/research_champions/MS185EM-v0.1.0.json) · [独立指针](data/local/soxs_template/research_champions/active_ms185em.json) · [检阅步骤](runbooks/ms185em-official-review.md)
- [增强计算](tools/soxs_template/z8_ms185em_kernel.py) · [原倍率重演](tools/soxs_template/z8_ms185em_proof.py) · [核验凭证](data/local/soxs_template/research_champions/ms185em-v0.1.0/parity.json)
- [原研究与依赖](https://github.com/chengquansen-comments/Quant/blob/1907b6b809a79decea2e4ad3a3b15cf5f604ee43/research/z8-ms184-20261231/README.md) · [历史验收](https://github.com/chengquansen-comments/Quant/blob/1907b6b809a79decea2e4ad3a3b15cf5f604ee43/research/z8-ms184-20261231/data/local/soxs_template/research/z8-ms184-187_20261231/08-audit/gates.csv)

两成本各重演 1,300 次审批，与冻结账本的增强申请和实批倍率一致。每档比对 34 个账本字段和 22 个分钟字段。历史验收 36 项通过、22 项未通过、5 项证据不足。八分块累计 PBO 全窗 4.29%，有 HYPE 后 51.43%。原倍率压力峰值约 99.94%，更重的固定本金冲击下超限日增多。历史复核凭证不能当作实际收据。

本目录运行 `python -B verify.py` 核对交付文件及只读身份。完整 Quant 工作区依照检阅步骤运行 `python -B -m tools.soxs_template.z8_ms185em_official verify`。实际收据、账户资料和私有快照均不随本次交付。规则说明仅摘取本次新增内容。

## 文件索引

- [data/local/soxs_template/research_champions/MS185EM-v0.1.0.json](data/local/soxs_template/research_champions/MS185EM-v0.1.0.json)
- [data/local/soxs_template/research_champions/active_ms185em.json](data/local/soxs_template/research_champions/active_ms185em.json)
- [data/local/soxs_template/research_champions/ms185em-v0.1.0/parity.json](data/local/soxs_template/research_champions/ms185em-v0.1.0/parity.json)
- [review-rule.md](review-rule.md)
- [runbooks/ms185em-official-review.md](runbooks/ms185em-official-review.md)
- [smoke_test.py](smoke_test.py)
- [strategy-rule.md](strategy-rule.md)
- [tools/soxs_template/z8_ms185em_kernel.py](tools/soxs_template/z8_ms185em_kernel.py)
- [tools/soxs_template/z8_ms185em_official.py](tools/soxs_template/z8_ms185em_official.py)
- [tools/soxs_template/z8_ms185em_proof.py](tools/soxs_template/z8_ms185em_proof.py)
- [tools/soxs_template/z8_ms185em_review.py](tools/soxs_template/z8_ms185em_review.py)
- [verify.py](verify.py)
- [manifest.json](manifest.json)
