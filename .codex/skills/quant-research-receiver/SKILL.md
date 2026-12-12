---
name: quant-research-receiver
description: 接收 Quant Research Hub 的冻结任务，校验版本和依赖，领取租约并在 Codex 恢复中断研究。
---

从 Quant 研究分支仓库根读取 [研究协议](../../../research_hub/PROTOCOL.md)。先 `python -B -m research_hub brief`，核对目标、依赖和 inbox，再 submit、status、claim、start。保存回执、任务原文和本地执行位置。只在领取确认后运行本地实验。按协议核对检查点哈希并在安全边界续跑；运行超时或失去围栏立即停在边界。遇远端冲突重读状态；网络错误重放同一操作；完成记录保留并停止重复执行。用 `python -B -m unittest discover -s research_hub/tests -p test_receiver.py -v` 检验。

Task 对应正式工作包。包内常规探索沿用已有授权与租约，记录变体和失败即可。依赖 Planning 决策的部分等待裁决，独立工作可继续。
