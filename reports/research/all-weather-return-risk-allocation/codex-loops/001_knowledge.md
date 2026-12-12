# AW-RR-LOOP-001 知识记录

范围为 RR-2B 和 RR-2C 已冻结、已复现的历史证据。RR-2C 主口径覆盖 2008-06-02 至 2026-11-30 的 4,654 个完成交易日，单边 10 基点，按原时钟在下一常规开盘成交。原归档的独立复算覆盖六条固定比例路径、216 条分口径指标及 1,728 条配对差值。首轮评估另见下方绑定状态。[RR-2C 冻结协议][c-protocol] · [RR-2C 独立复算回执][c-verify]

1. **RR-2B 的动态预算未过一级证据门槛。** `AW-RR-RR-2B@1.0.0` 的归档复现核对了 40 项输出。`rr2b-c-cond@1.0.0` 在同实现波动下，相对 RB40、现金替代 B 和同平均预算静态对照的净年化差分别为 −0.013、−0.089、−0.011 个百分点。对 RB40 的 63 日配对区块校正区间为 [−0.199, +0.133] 个百分点。`rr2b-c-cond@1.0.0`、`rr2b-c-def@1.0.0`、`rr2b-c-mrc@1.0.0` 为 `FAIL`，完整部署事件分别为 16、17、20 个。`rr2b-c-prem@1.0.0` 与 `rr2b-c-trend@1.0.0` 为 `PROVISIONAL`，分别只有 16、6 个事件，均未通过参数邻域和校正后增量门槛。[RR-2B 失败证据][b-fail] · [RR-2B 独立复现回执][b-verify]

2. **RR-2C 放宽预算约束增加了调仓机会，风险与终局门槛仍未通过。** `rr2c@1.0.0` 中，从 `F-EXACT-EQ@1.0.0` 到 `F-PENALTY-EQ@1.0.0`，222 个可成交月末中的实际调整从 26 增至 185 个，净年化仅增加 0.004 个百分点，最大回撤扩大 0.447 个百分点。九条预算可行域路径均超过最大回撤上限。初筛入选的 `J-RISK@1.0.0` 通过回撤与日 ES95 两项约束，但事后同实现波动下净年化较 RB40 低 0.342 个百分点，较现金替代 B 低 0.448 个百分点。19 条初筛路径和 6 条追加历史反事实合计有 0 条可交易路径满足全部终局数值门槛。[RR-2C 配置机制复算][c-mech] · [RR-2C 终局结果][c-final]

3. **95% 档的历史配对优势小，且对贡献集中敏感。** `AW-RR-2C-FIXED-SCALE@1.0.0` 的 `S95-J-MV@1.0.0` 与 `S95-RB40@1.0.0` 均通过历史最大回撤及日 ES95 门槛。10 基点常规执行时，净年化分别为 8.3795% 和 8.3525%，原始差为 +0.027 个百分点。用 BIL 按归档方法对齐事后实现波动后，差为 +0.166 个百分点，63 日区块、25 组筛选校正后的 95% 区间为 [−1.682, +1.963] 个百分点。原始配对在三个历史分段仅早段为正。分别移除最大正贡献年份 2015 年或商品弱势压力窗后，原始及等波动两种口径的剩余累计对数收益差均转负。这一降量试验在看到初筛结果后设定，证据限于已见历史。[固定比例协议][c-scale] · [指标][c-find] · [配对差值][c-pair] · [校正区间][c-ci] · [贡献剔除][c-leave]

4. **独立收益来源仍未识别。** `S95-J-MV@1.0.0` 的平均股票实仓为 34.14%，BIL 实仓为 7.50%，`S95-RB40@1.0.0` 分别为 30.32% 和 6.86%。同一 95% 目标缩放下，两者触发股票风险上限回退的月份也分别为 53 和 34 个。等实现波动只对齐单一波动指标，现有证据无法单独识别均值方差目标相对于股票、现金和风险上限回退的净贡献。在 RR-2B 中，`rr2b-c-trend@1.0.0` 的趋势符号与原战术动量完全重合，`rr2b-c-mrc@1.0.0` 的边际风险也来自原协方差。AW-ER 缺独立状态和可核验账本，暂缺独立机制证据。[固定比例实仓与回退记录][c-find] · [RR-2B 失败证据][b-fail]

5. **可重启条件。** 对 `S95-J-MV@1.0.0` 与 `S95-RB40@1.0.0`，重启取决于独立的新证据或另获授权的可证伪机制检验。可用证据包括样本外或逐时点冻结的配对账本，以及能隔离股票资金、股票 Euler 风险份额、SPY Beta 和 BIL 暴露的归因对照。事前冻结对象、风险资本、交易时钟、费用、延迟与停止判据，检验分段、20 基点、两类一开盘延迟、最大贡献剔除及配对校正区间。对 `AW-RR-RR-2B@1.0.0` 的稀疏预算信号，重启前须补齐阈值两侧独立事件数量及时间分布，并冻结分档减仓、恢复与确认条件。重复使用同一历史账本只用于复核既有结果。[RR-2C 历史验证协议][c-protocol] · [固定比例配对协议][c-scale] · [RR-2B 事件与推断协议][b-protocol]

## 首轮独立评估绑定

**已绑定，复算一致。** `S95-J-MV@1.0.0` 与 `S95-RB40@1.0.0` 的逐日账本经独立评估，两条路径在 3 档成本与 3 种执行时钟下的净年化和最大回撤与执行表吻合。执行表 18 行的净年化、最大回撤及日 ES95 与冻结表逐项核对，绝对误差均小于 `1e-12`。等波动区间沿用冻结统计表。[独立评估](001_evaluation.md) · [执行复算表](001_execution.csv) · [S95-J-MV 逐日账本][c-nav-mv] · [S95-RB40 逐日账本][c-nav-rb]

**证据等级为探索性历史诊断，本轮不支持晋级。** 10 基点常规执行下，`S95-J-MV@1.0.0` 的最大回撤较 `S95-RB40@1.0.0` 深 0.2882 个百分点。20 基点下，冻结股数和冻结目标重算两种延迟的最大回撤分别为 15.8232% 和 15.8047%，均超过 15.7748% 上限。加上第 3 条的校正区间跨零与收益贡献集中，现有结果尚不足以确认同档风险资本下有可重复的净收益增量。[独立评估](001_evaluation.md) · [执行复算表](001_execution.csv)

[b-protocol]: https://github.com/chengquansen-comments/Quant/blob/0c5c27980a68670dc7e17c9d57eb5785675c083f/reports/research/all-weather-return-risk-allocation/rr-2b/protocol.json
[b-fail]: https://github.com/chengquansen-comments/Quant/blob/0c5c27980a68670dc7e17c9d57eb5785675c083f/reports/research/all-weather-return-risk-allocation/rr-2b/failure_evidence.md
[b-verify]: https://github.com/chengquansen-comments/Quant/blob/0c5c27980a68670dc7e17c9d57eb5785675c083f/reports/research/all-weather-return-risk-allocation/rr-2b/independent_reproduction.json
[c-protocol]: https://github.com/chengquansen-comments/Quant/blob/738e4eb816ed9fbdadbc63bad28aec06f887a2e2/reports/research/all-weather-return-risk-allocation/rr-2c/protocol.json
[c-verify]: https://github.com/chengquansen-comments/Quant/blob/738e4eb816ed9fbdadbc63bad28aec06f887a2e2/reports/research/all-weather-return-risk-allocation/rr-2c/independent_reproduction.json
[c-mech]: https://github.com/chengquansen-comments/Quant/blob/738e4eb816ed9fbdadbc63bad28aec06f887a2e2/reports/research/all-weather-return-risk-allocation/rr-2c/mechanism_findings.md
[c-final]: https://github.com/chengquansen-comments/Quant/blob/738e4eb816ed9fbdadbc63bad28aec06f887a2e2/reports/research/all-weather-return-risk-allocation/rr-2c/final_result.json
[c-scale]: https://github.com/chengquansen-comments/Quant/blob/738e4eb816ed9fbdadbc63bad28aec06f887a2e2/reports/research/all-weather-return-risk-allocation/rr-2c/fixed-scale/protocol.json
[c-find]: https://github.com/chengquansen-comments/Quant/blob/738e4eb816ed9fbdadbc63bad28aec06f887a2e2/reports/research/all-weather-return-risk-allocation/rr-2c/fixed-scale/findings.md
[c-pair]: https://github.com/chengquansen-comments/Quant/blob/738e4eb816ed9fbdadbc63bad28aec06f887a2e2/reports/research/all-weather-return-risk-allocation/rr-2c/fixed-scale/paired_contrasts.csv
[c-ci]: https://github.com/chengquansen-comments/Quant/blob/738e4eb816ed9fbdadbc63bad28aec06f887a2e2/reports/research/all-weather-return-risk-allocation/rr-2c/fixed-scale/paired_uncertainty.csv
[c-leave]: https://github.com/chengquansen-comments/Quant/blob/738e4eb816ed9fbdadbc63bad28aec06f887a2e2/reports/research/all-weather-return-risk-allocation/rr-2c/fixed-scale/leaveouts.csv
[c-nav-mv]: https://github.com/chengquansen-comments/Quant/blob/738e4eb816ed9fbdadbc63bad28aec06f887a2e2/reports/research/all-weather-return-risk-allocation/rr-2c/fixed-scale/paths/S95-J-MV.csv.gz
[c-nav-rb]: https://github.com/chengquansen-comments/Quant/blob/738e4eb816ed9fbdadbc63bad28aec06f887a2e2/reports/research/all-weather-return-risk-allocation/rr-2c/fixed-scale/paths/S95-RB40.csv.gz
