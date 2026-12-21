# Z3 短线改造规划

2026-12-21 · 研究提案 `Z3-ST@0.1.0` · 仅核对既有账本和样本分布，未回测新规则，未改正式策略

**首轮只回答一个问题。** Z3 新开 ETH、SOL 或 V7 从 1 倍加到 1.25 倍时，原样执行、暂缓一小部分、按原计划进入后再撤回失效部分，哪一种扣费后的复利和回撤更好？先排除交易成本、少持仓和个别行情带来的改善，再考虑把预算偏向强者。

这里把短线定义为**用接下来 1、3、5 个有效日收盘检验一笔新增风险**。不要求第五天平掉底仓。只在现有日线时钟上行动，不新开日内策略。以下数字分为历史计数与方案示例，后者均待冻结。

## 一、保留哪些规则

- **基线**为 [Z3.73-20@0.1.0 的登记记录](../../research/z3-20261220/data/local/soxs_template/research_champions/Z3.73-20-v0.1.0.json)。沿用 Z2 v1.3.0 的加密与晴雨 V7 信号和保护。组合按权益复利。保留 1.05 基础系数、加密 21／252 日下行风险预算、每日原始预算最大变化 0.05、应用系数上限 1.20、仓内趋势倾斜和保证金压力保护。1.20 是加密预算系数上限，不能当作全账户名义上限。不开独立 BTC 空头。
- **时钟**沿用加密 UTC 20:00 完成日线和 V7 纽约常规盘日线。组合在纽约共同收盘只用当时已完成且可见的数据，下一共同收盘应用新预算。V7 原生换档保留次常规开盘规则。短线层不得把外层预算提前给子仓。北京时间 08:00 报价与决策分开。小时线不产生交易点，节假日不虚构共同收盘。
- **执行**固定原报价和成交模型。单独保留 [Z3.84-risk-50@0.1.0](../../research/z3-20261220/data/local/soxs_template/research_champions/Z3.84-risk-50-v0.1.0.json) 对同一净数量的影子报价。它不产生第二笔仓位，模拟成交不计入实收。正式版登记审计 PBO 为 80%，未通过标准，独立前瞻待验。指定基线只提供比较对象。

## 二、先看有多少机会

计数来自已核验的 [Z3 历史账本](../../research/z3-20261220/data/local/soxs_template/research/z3-factorial-77_20261220/ledger.json)，覆盖 2021-10-06 至 2026-12-10，共 1,301 个纽约共同收盘。主、压成本分别计数，下表相同，不能把两次计数相加。只统计相邻共同收盘目标从零转正，样本首日已有目标的仓位不算新开。持续长度按连续正目标行数计算，截止日未结束的片段不进入已结束分母。

| 标的 | 新开目标 | 已结束 | 仅持续 1 次收盘 | 持续不超过 3 次 | 持续不超过 5 次 |
|---|---:|---:|---:|---:|---:|
| BTC | 14 | 14 | 6 | 11 | 11 |
| ETH | 56 | 55 | 17 | 23 | 24 |
| SOL | 42 | 41 | 11 | 14 | 14 |
| HYPE | 17 | 16 | 5 | 7 | 9 |

**ETH、SOL 先做。** 96 个已结束片段中有 28 个只持续一次收盘，37 个不超过三次。98 个起点分布在 68 天，2021 至 2026 年分别为 3、8、12、14、12、19 天。仅合并两币重叠片段后剩 38 段，若再合并间隔不超过 1、3、5 个空白收盘的片段，分别剩 33、22、19 段。这些是样本密度诊断，危机和恢复期还可能进一步相关。HYPE 的 17 次中 16 次在 2026 年，BTC 仅 14 次，两者先观察，避免分币寻优。

**V7 先看普通加档。** 用 [V7 存档](../../research/z3-20261220/data/local/soxs_template/research/z1-independent-falsification_20261129T131809_284244Z/v7_input_export.json) 和 [续接账本](../../research/z3-20261220/data/local/soxs_template/research/z2-joint-order-replay_20261211/v7_order_inputs.json) 的执行日资金目标统计。40 次从低档升到 1.25 倍，其中 38 次从 1 倍升档，18 次仅维持一至两个交易日便回到 1 倍。其余 2 次从 0.75 倍恢复，单列。升到 2 倍只有 3 段，共 13 天，2023 年两段、2026 年一段，不据此优化反转参数。

**持续短只说明值得查。** 目标变化不代表成交，资金倍数不等于实际杠杆。不能用最终持续天数挑选入场日，也不能从这张表推断交易亏损。已见历史、ETF 代理和原生合约重叠期分别报告。

## 三、四项改造

| 环节 | 加密 | 半导体 V7 |
|---|---|---|
| 择标 | 只看原保护后允许新开的 ETH、SOL。两币都有资格时，单独测试 15 日对数收益为正且相对另一币领先的币能否按原额进入。另一币暂缓小额，留现金。21 日仅作邻档。单币有资格时照原版，避免强行排名。 | SOXX、SMH 各自保留原方向和工具映射。筛选对象是普通升档带来的新增风险。防守、强制回补、换向和维持仓位的微调均排除。 |
| 择时 | 比较原样、延后一小部分和成交后失效退出。先比较同一事件，再研究择标是否额外有效。 | 比较普通升档一次到位与暂缓一小部分。下一根完成日线仍在原进攻档才允许继续。保留原减仓、反转续持、周度维护和退出。 |
| 仓位 | 以本次新增目标为分母，旧仓不动，预留额不跨币、不借给 V7。基线目标收缩时同步下调。 | 仅对 1 到 1.25 倍的增量操作。先算各模块，再按合约有符号合并，核对总名义和压力，不能削弱原有对冲。 |
| 风控 | 硬保护优先。已撤部分只有修复后才分档恢复，禁止亏损摊平、借保护现金追强或自动开空。 | 保护优先于进攻。已有退出、条件意图、部分成交和剩余委托分别核对，按净差额处理。若拆分会反向增险，放弃该次拆分。 |

### 一笔交易怎样处理

以下是准备对照的互斥路径。调整比例只用于演示仓位守恒。加密的同伴指 ETH 与 SOL 中的另一币，比较自同一锚点起的对数收益差。择标、节奏、退出分别验证，不把多个变化一次叠加。

1. **原样进入**。保留正式版在同一信息集下的目标、成交约束与成本，持续记录未成交和错失收益。
2. **分批进入**。假设 ETH 由零升至组合权益的 20%，试验暂缓新增量的 10%，则初次目标为 18%，预留 2 个百分点。首个后续共同收盘仍有原资格且相对信号锚点的累计对数收益为正，下一适用时点最多恢复一半。再一次确认且相对同伴不弱，才恢复余量。目标始终不超过当时原版上限。若原版降至 12%，以 12% 为上限，原版主动减掉的额度优先冲销预留，历史预留不能叠加。V7 的确认条件按当日是否仍在同一进攻档判断，不套用币种强弱。同等暂缓比例下，首次资金请求为 1 + 0.25 × 90% = 1.225 倍，再走原有上限和净额检查。
3. **入场后快退**。该组按原版进入，首个确认成交之后才评价持有表现。拟在第一个完成收盘观察，第三个收盘若该笔扣除已知成本及预估退出成本后仍为负且相对同伴落后，下一适用时点撤一小档。第五个收盘仍弱且跌破预先锁定的支撑带才撤第二档。若盈利且强势，交回原趋势规则续持。若原保护先触发，立即按原计划处理，不等第三或第五次收盘。
4. **修复和结束**。快退组若未破位，以成交锚点为修复线，若已破位则用冻结的支撑带上沿。日线重新站上修复线才允许恢复一半，下一次仍站稳并重新相对走强才恢复其余。收盘再失守就停止恢复。观察期末仍未确认的额度留现金，后续仅按各组的确认或修复规则恢复或在原目标归零时注销。禁止到期机械买回。旧仓漂移、补挂和部分成交都不重启计时。

共用原版事件编号。入场确认从信号锚点算，持有损益从各自真实或模拟成交算，未成交不启动持有时钟。按日记录原目标、保护后上限、可调整增量、预留、已成交、在途、失效原因和下一次允许行动的时间。单日最多推进一档，硬保护不受此限。

## 四、按什么顺序做

| 次序 | 研究版本 | 只改变什么 | 决策依据 |
|---|---|---|---|
| 0 | `Z3-ST-Audit@0.1.0` | 重建原版事件与成交，不改目标 | 先按真实可执行时点核对首日、三日、五日净贡献、最大有利和不利波动、资金费、未成交及回补损耗。所有新开都要计入，提前退出按原路径结算。 |
| 1 | `Z3-ST-Entry@0.1.0`、`Z3-ST-Exit@0.1.0` | ETH、SOL 分批进入和失效退出各自对原版，互不叠加 | 若损失主要出现在第三个收盘前，快退可能来不及。若盈利集中在首日，延后入场会错失收益。两者都无净改善就保留原版。 |
| 2 | `Z3-ST-Select@0.1.0` | 只增加仓内择标约束 | 与原有趋势倾斜、同比例留现金对照。等敞口后优势消失，归因为少承担风险。 |
| 3 | `Z3-ST-V7@0.1.0` | 单独验证普通加档的节奏 | 检查延后成本、跳空、原减仓优先级和错过的反弹。稀疏 2 倍档保持原状。 |
| 4 | `Z3-ST-Joint@0.1.0` | 对预先列出的组合做完整账户复验 | 同日两仓新增风险先做联合压力测试。先限制新增，再按母版处理存量。分别归因择标、时点、风险剂量和执行，保留失败项。 |

首轮先看**分批进入**。它能直接处理只维持一两个收盘的目标。快退组用于检验是否值得保持首日参与。若首日盈利抵消了短持损耗，优先评估快退组。若损耗主要来自未成交，先保留信号，再单独查执行。

### 进入回测前的条件

- 先在开发数据中核对各判据两侧、邻近值、年份和独立事件数。把同一危机、重叠仓位和恢复期合并。样本越稀疏，首档越小，后续要求更多确认。确定步长、时限、修复、未成交、缺数和停止条件后再冻结。未确认输入不生成新的进攻目标。
- 使用独立研究版本，冻结完整试验族及每个变体 ID、参数邻域、时钟、可见性、共同窗口、预热、本金、双成本和评分。单独保存协议和结果，记录淘汰项。回测与正式实现共用 SaaS 的纯计算 `Step()`，原版参数与状态保持独立。逐笔计入成交费用、资金费和滑点。部分成交按数量入账，空置的机会损失单独归因，避免在净值中重复扣减。限价不能假设必成，见 [SEC 限价单说明](https://www.investor.gov/introduction-investing/investing-basics/glossary/limit-orders)。
- [基线协议](../../research/z3-20261220/data/local/soxs_template/research/z3-factorial-77_20261220/protocol.json)和[原结果](../../research/z3-20261220/data/local/soxs_template/research/z3-factorial-77_20261220/results.json)用于核对口径。沿用主、压成本 10／30 基点。主排序取两成本较低的 Calmar，并要求两成本分别严格优于同窗基线。收益、回撤、尾损、换手、上涨捕获和稳健性分列。另做等平均敞口、相同风险削减量及延迟一个日决策的对照。
- 按 `z2-robustness@1.0.0` 复验。126／252 收益不重叠窗口首尾对齐各至少四窗、胜率各 ≥60%，PBO ≤20%，两成本 DSR 均 ≥95%，邻域通过率 ≥70%。独立正贡献事件至少五个，最大份额 ≤30%，前三 ≤60%，同时披露有效事件数和负贡献。撤销最佳事件、延迟一日和匹配平均敞口后双成本仍须改善。按时间滚动外推并另做独立前瞻，证据不足或失败保留探索状态，全部通过再人工复核。

## 附录 · 复核样本

在本提交根目录用 Python 标准库运行下列代码。只读冻结文件，校验登记摘要和协议、账本绑定。币种列按 BTC、ETH、SOL、HYPE 排列。V7 使用执行日 `book.target`，不把信号日和执行日混用。

```python
from pathlib import Path
from collections import Counter
import json, hashlib

root = Path("research/z3-20261220")
reg = root / "data/local/soxs_template/research_champions"
def load(p, sha=None):
    raw = p.read_bytes()
    if sha:
        assert hashlib.sha256(raw).hexdigest() == sha
    return json.loads(raw)
ptr = load(reg / "active_z3.json")
cfg = load(reg / ptr["record"], ptr["sha256"])
assert ptr["strategy"] == cfg["strategy"] == "Z3.73-20@0.1.0"
def evidence(suffix):
    (p, h), = [(p, h) for p, h in cfg["evidence"].items() if p.endswith(suffix)]
    return load(root / p, h)
prefix = "z3-factorial-77_20261220/"
a = evidence(prefix + "ledger.json")
p = evidence(prefix + "protocol.json")
r = evidence(prefix + "results.json")
for f, h in [("protocol.json", r["protocol_sha256"]),
             ("ledger.json", r["artifacts_sha256"]["ledger.json"])]:
    assert [h] == [v for k, v in cfg["evidence"].items() if k.endswith(prefix + f)]
d = a["dates"]
assert d == sorted(set(d)) and len(d) == 1301
old = evidence("/v7_input_export.json")
tail = evidence("/v7_order_inputs.json")["scenario"]
for cost in ("main", "stress"):
    t = a["targets"][cost][ptr["strategy"]]
    events = []
    for i in range(1, len(d)):
        for j in range(4):
            if t[i-1][j] == 0 and t[i][j] > 0:
                e = next((m for m in range(i+1, len(d)) if t[m][j] == 0), len(d))
                events.append((i, j, e))
    print(cost, d[0], d[-1], p["costs"][cost])
    for j in range(4):
        s = [(i, e) for i, z, e in events if z == j]
        print(j, len(s), sum(e == len(d) for i,e in s),
              [sum(e < len(d) and e-i <= n for i,e in s) for n in (1,3,5)],
              Counter(d[i][:4] for i,e in s))
    es = [(i,e) for i,j,e in events if j in (1,2)]
    starts = sorted({i for i,e in es})
    print(len(starts), Counter(d[i][:4] for i in starts))
    for gap in (-1,1,3,5):  # -1 仅合并重叠，其余允许相隔指定数量的空白收盘
        spans = []
        for i,e in es:
            if not spans or i - spans[-1][1] > gap:
                spans.append([i,e])
            else:
                spans[-1][1] = max(spans[-1][1], e)
        print(gap, len(spans))
    b = {v["date"]:v["target"] for v in old[cost]["book"]["ledger"]}
    for v in tail[cost]["book"]:
        assert b.get(v["date"], v["target"]) == v["target"]
        b[v["date"]] = v["target"]
    x = [b[t0] for t0 in d]
    for level in (1.25, 2.0):
        rises = [i for i in range(1,len(d)) if x[i-1] < level and x[i] == level]
        ends = [(i, next(m for m in range(i+1,len(d)) if x[m] != level)) for i in rises]
        print(level, len(rises), Counter(d[i][:4] for i in rises),
              Counter(x[i-1] for i in rises), sum(v == level for v in x),
              Counter(x[i-1] for i,e in ends if e-i <= 2 and x[e] == 1))
```
