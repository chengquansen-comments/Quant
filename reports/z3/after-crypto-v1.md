# Z3 决策时钟 v1.0.0

自纽约交易日 2026-12-24 起，Z3 使用 `z3-after-crypto@1.0.0`。读取 `active_z3_clock.json`。纽约估值保留实际常规收盘时间 `close`，同日加密信号使用 UTC 20:00 的 `crypto_cut`，两者都完成后于 `decision_ms = max(close, crypto_cut)` 决策。基础登记与历史入口仅用于核验，正式连续账本使用 `python -B -m tools.soxs_template.z3_decision_clock append <包路径>`，包增加 `clock` 版本，双成本帧按同日已完成加密信号重算 protected 与 plan。使用同模块 `verify` 获取正式相邻权重，`plan <私有请求路径>` 统一调用 V18 与影子一次。无共同交易日不新增决策。以下旧版入口按本段替换。

[时钟及核验入口](../../tools/soxs_template/z3_decision_clock.py)

2026-12-24 纽约提前收盘按北京时间 02:00 估值，04:00 加密日线完成后决策。主成本 ETH 31.3465%、SOL 14.2658%、HYPE 0%、SOXS 空头 0.4107%。压力成本 ETH 30.9874%、SOL 14.0965%、HYPE 0%。本次是用户指定时钟的功能复算，沿用既有研究验收状态。正常冬令时、夏令时和两次提前收盘均检查了决策前后边界。
