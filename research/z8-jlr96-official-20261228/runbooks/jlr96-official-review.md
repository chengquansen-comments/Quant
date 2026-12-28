# JLR96 正式只读检阅与三仓研究基准

2026-12-28 用户指定 `Z8.JLR96@0.1.0` 为正式只读策略。三仓研究均以该组合内对应的仓位、资金和风险许可为起点。JYP06 与 Z3 的并列检阅、J01 默认组合检阅、其他前瞻记录均保留。该指定没有启用实盘、委托、定时任务或自动晋升。

## 先核对登记

在 Quant 根目录使用冻结研究环境。不得关闭 Python 断言。

```powershell
$env:PYTHONPATH=Join-Path $env:USERPROFILE 'AppData/Local/Temp/quantsaas-z2-python-numpy126'
$env:PYTHONIOENCODING='utf-8'
python -B -m tools.soxs_template.z8_jlr96_official verify
python -B -m tools.soxs_template.z8_jlr96_official baseline crypto
python -B -m tools.soxs_template.z8_jlr96_official baseline v7
python -B -m tools.soxs_template.z8_jlr96_official baseline third
```

登记目录为 `data/local/soxs_template/research_champions/`。用 `active_jlr96.json` 读取冻结版本，用 `active_three_sleeve_baseline.json` 读取三仓索引。索引中的表格路径相对登记目录。校验失败时停止，不覆盖正式记录。使用同一模块的 `replay` 可从原研究输入重算双成本各七条历史路径，并复核两档各 1300 个正常决策期。回放不会推进正式账户。

## 三仓独立研究

| 入口 | 研究基准 | 关键边界 |
|---|---|---|
| crypto | Z8.JLR-C2-two@0.1.0 | BTC、ETH、SOL、HYPE。保留原 BTC 轮换、非正常档和底部保护，普通弱势和放量降档，背离单独暂停，314/355 与 345，关闭 WXC15 |
| v7 | Z8.JLR-V3-guarded@0.1.0 | SOXX 和 SMH 两条短模块各 30%，SMH 方向 40%。保留原弱势等待、斜率及深跌。外层放大 1.4，触发名义 0.95，防守 0.5。SOXS 空头保留负号 |
| third | JLR96 的 boost，执行层 parkBoost | 195 月初正分最高的 LLY、GLD、SLV 或 BNO。保留未用预留，原上限内按 1.5 倍乘额度与分数双曲正切。首加最多 2.5 点，续加 5 点。不用 X109 首买限制或提前归还。实盘对应工具分别为 LLY、XAU、XAG、BZ，须另核合约身份和单位 |

原冻结元组为 `["two","guarded","boost",true,false,12,0.95,"admit",true]`，跨日义务采用 net。结构 20 组、32 项。351 投票和双核心 1.075 倍申请保留，按实际剩余数量加权共同期仓龄，再按各腿压力加权成双核均龄。6 至 18 期平滑，中心 12 期，最多扣留存的 25%，每期变化不超过 12.5 点。第三仓和加密新增保留 80% 审批。V7 的 95% 压力线与外层 0.95 名义门槛分开计算。有可降低的新增风险时，允许 V7 连带缩小已有腿的目标。恢复首步 6.25 点，随后 12.5 点。下一期预留只减去本次 V7 压力审批明确拒绝的名义。未成交的卖单不提前释放资金。

历史从 2021-10-06 至 2026-12-10，固定 75000 U 执行。主成本 main 与压力成本 stress 各有三张表。按 decision、settlement、cost 同窗联结。2025-09-05 分成 982 和 318 期，保留连续库存。日历回撤含周末，Calmar 使用共同收盘净值。主压中较低的 Calmar 排名，沿用 z2-robustness@1.0.0 各项验收。先报分仓变化，再完整组合重演、匹配平均敞口、检验异常执行与事件集中度。正式指定不改变未通过的原始门槛。

| 列 | 解释 |
|---|---|
| net_usdt、contribution | 该仓本期净现金和对组合收益率的贡献。V7 计对应调拨费，第三仓扣除重复记入的部分。三仓相加核对组合 |
| gross、reserve | 该仓按原账本计量的名义占比，以及全账户第三仓预留。reserve 在三表重复出现，只读一次 |
| portfolio_net_usdt、portfolio_index、approval_stress | 全组合本期净现金、复合收益指数、申报后压力，均只读一次 |
| held、pending、target 后缀 | 当期决策前模拟库存、记录的新增在途和本期目标占比。目标不等于成交。V7 长窗为日级代理，用 prior 和 next 追踪义务 |
| pre_age、age、prior、next 后缀 | 双核心仓龄前申请、实际模拟仓龄、原有义务、V7 下一期净义务 |

历史对照可用 Python 调用 `tools.soxs_template.z8_jlr96_official.ledger(cost, case)`。场景为 normal、single、stuck、half、half3、exOil、native。原生 94 期独立起账。加密减仓半量及延迟执行仍有压力超线，历史等敞口、集中度、跨期和 PBO 有反证，独立前瞻不足。

## 明确指定 JLR96 的账户检阅

首个可登记共同收盘为纽约 2026-12-28，对应北京时间 2026-12-29 05:00。沿用 `z3-after-crypto@1.0.0`，取纽约实际收盘与同日 UTC 20 时加密日线两者较晚者。小时数据不产生交易时点。查看 `verify` 返回的 state、complete、next_close 和 parent。没有本期完整凭证时 `targets` 必须拒绝输出。禁止从历史表、J01、JYP06、Z3 或其他模拟账户代填。

本机输入位于 `data/local/soxs_template/private/jlr96/`，连续凭证位于其 `official-v1/`。原账户资料不外发。使用已核对的主成本前置组件和真实统一账户。当前入口复算仓龄及最终风险审批，不自动生产前置行情、仓位、信号或账户输入。

| 输入 | 约束 |
|---|---|
| strategy、modules、stage、cost | Z8.JLR96@0.1.0、登记顺序的 two 和 guarded 完整版本及 boost、post_allocation_pre_age、main |
| day、clock、decision_ms、source_end_ms、upstream | 最新共同日及本版时钟，两个时间均为决策截止毫秒，上游对应日期凭证的原字节 SHA256 |
| parent、registration | 当前链头和正式记录的 SHA256。首期二者相同 |
| assets | BTC、ETH、SOL、HYPE、SOXS、SOXL、SPY、LLY、XAU、XAG、BZ 按顺序添加 USDT 后缀 |
| pre_age_core、prior_core、inventory_age | 七腿有符号仓龄前申请和跨日义务占统一权益比例，七腿逐笔核实的剩余仓龄。V7 义务须和上一期 next_v7 对齐 |
| third、reserve、third_limit | 四腿目标、预留与核准上限占比，最多一个正目标。不得使用剩余槽位 |
| snapshot、snapshot_sha256、inventory_asof、reconciled | 相对于私有目录的真实只读快照、原字节哈希、与快照 end 相同的毫秒时点、已核清标志。收盘后采集，核验不超过 15 分钟，按原 13 工具清单检查外部头寸和普通、条件在途，排除未归属仓位 |
| initial_state | 仅首期。含本版 strategy、verified、前一共同日 day、逐项核对的 state。state 含 age_cut 两项、deferred、up、next_v7 三项。后续按链恢复 |

```powershell
python -B -m tools.soxs_template.z8_jlr96_official append <本机已核对的JLR96私有输入包>
python -B -m tools.soxs_template.z8_jlr96_official targets
```

仅写入本版独立只读检阅收据。首份收据没有上一期正式目标。出现 review_pending 时报告风险缺口。收盘检阅始终为 submission_approved=false，不产生订单、调拨或交易授权。
