# 复核

签出固定代码 133a403d67fd31d75d9f0d41dfe599599fd3603e，从现有冻结 Git 对象生成同样八文件。

    python -B -m research_hub.v42_m2_h3_gate <empty-output-dir> --code 133a403d67fd31d75d9f0d41dfe599599fd3603e

复算只读取固定协议、研究汇总、事件及价格文件摘要，不读取行情以计算候选状态。核对旧门槛、两个候选的明确部分及待批准项，纸面例与实际覆盖分列。
