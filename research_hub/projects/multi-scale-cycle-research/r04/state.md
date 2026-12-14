# R04 · 2026-12-14 · Evaluation 自审

冻结点 7bb95c245a2cddc6033c24e332784329f838fb5c。两个风险因子均 REJECTED，原因在 results.json。2024 和 2026 年均反向，独立前瞻为零。单项 Down 对两只 ETF 都更好。禁止调整原门槛或另择区间，不进入 L3。独立代码自审以 csv 逐行标签和 SciPy BFGS 解逻辑模型，不引用主模型代码。1,398 个标签全部相同，B 和 X 最大概率偏差小于 3e−9，逐块取样检验重现。不是独立第三方验证。转向新辨认出的 Z2 冻结篮子。

补充基线审计：us_daily_pipeline/SOXS_V129_FUTURE_PROTOCOL.md 固定 2026-10-12 及以前为 BASELINE_ONLY，严格宏观前推需退两个完整 NYSE 会话，KEEP_V1_9。主工作区策略数学引擎另有 soxs-v19-template-rebuild 1.0.0，作为独立模板可作历史研究，不是原冠军账本，缺历史分配、真实借券、保证金和召回。这里只核对了真实行情，未测试 SOXS 策略。
