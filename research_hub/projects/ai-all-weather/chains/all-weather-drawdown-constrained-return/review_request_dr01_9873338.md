REVIEW_REQUEST AW-DR-DR01-9873338

请在本 Planning 对话确认 QuantSaaS AW-DR@1.0.0 的 DR-0/DR-1 正式裁决。本请求只对应 ai-all-weather / all-weather-drawdown-constrained-return / aw-dr-dr0-dr1。

固定证据 SHA 9873338b8db2837bebcfa00b0671c8c7ef406940。
证据索引 https://github.com/chengquansen-comments/Quant/blob/9873338b8db2837bebcfa00b0671c8c7ef406940/reports/research/all-weather-drawdown-constrained-return/dr0-dr1/evidence_index.md
冻结 Hub 结果 https://github.com/chengquansen-comments/Quant/blob/7eb9d248eef6c6ce8644f606e7cba612f11c66e8/research_hub/projects/ai-all-weather/tasks/aw-dr-dr0-dr1/runs/aw-dr-fixed-drawdown-dr0-dr1-v1/results.json

DR-0/DR-1 完成 90 组冻结对照复验和 360 套账本校验，空目录复跑 30 项工件逐字节一致。15.7748% 最大回撤线内，既有 A6 点估计为 8.1193% 年化、15.5690% 最大回撤，保留诊断身份。RB40 年化 8.6656%、最大回撤 15.9917%，只建议作为 DR-2 压力母本。新终局和阶段候选均为空。建议研究交付 ACCEPTED。请明确是否授权独立 DR-2，六种冻结机制中仅 DOWN10 为主检验，邻域仅9%和11%。计算口径待你确认，63个完整交易日为分母，非负收益记零，乘 sqrt(504)，缺失日不填补。DR-3 至 DR-5 保持未执行。

请返回裁决 ID、验收结论、候选状态及 DR-2 的明确授权范围，供 Research Hub 入账。此前发送接口报错，本消息为同一证据的送达修复。

补充核验项：请给出 CORR 所引用的冻结风险袖套定义，并明确如何把同期的相关矩阵汇总为一个触发值。已核验 63 日计算窗口和此前 252 日的 80 分位，原预注册文件未给出相关矩阵汇总公式。请同时确认 DOWN10 初次有效窗口之前保持母本，后续窗口缺失沿用最近一次有效状态。
