---
name: quant-research-publisher
description: 打包、校验并发布 Quant Research Hub 的可复核证据，返回固定 GitHub 证据链接和提交回执。
---

按 [研究协议](../../../research_hub/PROTOCOL.md) 构建八文件包。只发布复核所需的汇总、冻结清单和授权证据引用。人工检查敏感字段、披露范围和市场数据级别，处理后运行 publish。不要修改冻结规则或已提交运行。凭证告警仅修正待发布包且不要回显匹配内容。远端响应不明确时重试原 operation ID，随后用 verify 复核。分享回执的 commit 和 runs 下 README/results 链接。用 `python -B -m unittest discover -s research_hub/tests -p test_publisher.py -v` 检验。

同一工作包的相关实验和失败记录可以批量归档，用 BRIEFING 分享阶段证据索引。正式 publish 会把工作包转入 RESULT_READY，保留给正式阶段成果。
