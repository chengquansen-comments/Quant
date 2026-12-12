---
name: quant-research-observer
description: 扫描 Quant Research Hub 的跨项目状态、待审证据、知识及依赖，生成增量 Briefing。
---

按 [研究协议](../../../research_hub/PROTOCOL.md) 运行 `python -B -m research_hub brief`，基于上次已发布 head 运行 `brief --since <head>`。按工作包批量汇报新增实证结果、有效机制、失败、下一步和真实阻塞，保留证据等级。用 `brief --knowledge <关键词>` 回查失败和历史记录。游标不属当前分支时全量扫描并报告原因。常规 BRIEFING 发出后继续原授权内研究，关键决定才进入等待。正式审阅先校验再导入。用 `python -B -m unittest discover -s research_hub/tests -p test_observer.py -v` 检验。
