---
name: quant-research-observer
description: 扫描 Quant Research Hub 的跨项目状态、待审证据、知识及依赖，生成增量 Briefing。
---

按 [研究协议](../../../research_hub/PROTOCOL.md) 运行 `python -B -m research_hub brief`，基于上次已发布 head 运行 `brief --since <head>`。从回执快照读取任务和证据，报告新增或变化、待审、阻塞和跨项目依赖。摘要保留原始证据等级与不足。用 `brief --knowledge <关键词>` 回查失败和历史记录。游标不属当前分支时全量扫描并报告原因。未经验证的跨对话送达保持为人工打开 GitHub 链接；收到审阅后先校验再导入。用 `python -B -m unittest discover -s research_hub/tests -p test_observer.py -v` 检验。
