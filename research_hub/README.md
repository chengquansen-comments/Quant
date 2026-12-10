# Quant Research Hub v1.0

GitHub 私有研究分支保存跨对话的任务、证据、审阅、决策和知识。QuantSaaS Lab 继续计算和持有原始数据。研究入口从仓库根运行，依赖 Python 3.11、Git 和 [jsonschema](requirements.txt)。

- [项目登记](projects.json)与 [BTC v3.0 目标、Cowen 原文和 v2.0 证据](projects/crypto-cycle-surface/objectives/v3.0.json)
- [运行协议](PROTOCOL.md)与[五类 JSON Schema](schemas/)
- [M0 审计和下一阶段](AUDIT.md)
- [接收](../.codex/skills/quant-research-receiver/SKILL.md)、[发布](../.codex/skills/quant-research-publisher/SKILL.md)、[观察](../.codex/skills/quant-research-observer/SKILL.md)与[测试](tests/)
- [试点总索引](projects/crypto-cycle-surface/) · [实际交付、回执和测试](DELIVERY.md)
- [Quant Communication Layer 交付索引](communication/communication_delivery.md)

```powershell
python -m pip install -r research_hub/requirements.txt
python -B -m research_hub brief
python -B -m unittest discover -s research_hub/tests -v
```
