"""SW04 只读恢复诊断，输入与原 measure.getdata 一致。无需账户或回放引擎。

所有表使用 cost、key、scenario。比较表的 ref 为对照完整版本，leg 为核心仓。
日期指决策日，所有金额均按各自路径当期期初权益归一。跨日加总只表示累计
占比，不能解释为现金、收益或独立事件。1e-8 是原逐日验收容差，1bp 只看敏感度。

cause_summary 按 stage 区分目标 target 与下次共同收盘模拟库存 inventory。
n 是原始总名义上升且归还版增量需求为正的天数，demand 是逐腿需求之和。
gap_rate 与 ref_gap_rate 分别以同一 demand 为分母。worse 与 better 计天数。
worse_sum 累计恶化正差，better_sum 累计改善绝对值，delta_sum 含容差内小差。
其余分解只统计恶化日。target_worse/equal/better 按截断后的目标缺口比较。
same_targets 看实际七腿中本仓的目标是否相同。target_sum 是同期有符号目标
缺口差，residual_sum 为库存差减目标差，混有起始持仓、规模、限额和成交影响。

cause_buckets 的 bucket 是当日较高预留的最后一层约束，按无超额 no_excess、
仍有被动预留 passive、旧仓高于目标 old、其余 goal 互斥分类。金额另外按
先旧仓再目标增量最后被动额拆分，三项加总只计超过对照 R 的部分。该分解检查
本金占用，不代表其导致了相同数额的核心缺口。cause_days 保留任一阶段恶化的
决策，字段 gap 是当日未到位权重，delta 为本版减对照，含两核同升标志 both。

cause_backlog 每段连续旧仓占用大于当日目标记一次，n 为所见正缺口日数。
clear_day 是下一次旧仓不超过当时目标的决策日，censored 表示观测结束。
above_initial 表示解除时仍高于起始目标。价格、权益和目标变化均可结束该段，
这段时间不能解释为某笔订单成交、资金到账或实际复用所需时间。
"""
import numpy as np


# 与 measure.BASE 和 measure.RET 一致，离线复核无需导入历史研究工具。
BASE = "Z8.J01-vote-style25@0.1.0"
RET = "Z8.SW02-return@0.1.0"
EPS = 1e-8
BP = 1e-4
BUCKETS = ("no_excess", "old", "goal", "passive")


def _backlog(tags, days, book):
    old, goal = book[:, 3], book[:, 4]
    short = old - goal
    edges = np.flatnonzero(np.diff(np.r_[False, short > EPS, False]))
    for i, j in edges.reshape(-1, 2):
        ended = j < len(book)
        yield dict(**tags, start=str(days[i]), last=str(days[j-1]), n=int(j-i),
                   initial_old=float(old[i]), initial_goal=float(goal[i]),
                   peak=float(short[i:j].max()), gap_sum=float(short[i:j].sum()),
                   censored=int(not ended), clear_day=str(days[j]) if ended else "",
                   clear_old=float(old[j]) if ended else None,
                   clear_goal=float(goal[j]) if ended else None,
                   above_initial=int(old[j] > goal[i] + EPS) if ended else None)


def _reserves(book, control):
    r, old, goal, idle = book[:, [0, 3, 4, 6]].T
    base = control[:, 0]
    more = r - base > EPS
    kind = np.where(~more, 0, np.where(idle > EPS, 3, np.where(old-goal > EPS, 1, 2)))
    # 先覆盖已有义务。对照已预留部分不再重复计入。
    first = np.maximum(base, old)
    second = np.maximum(first, goal)
    amounts = np.column_stack((first-base, second-first, (r-second).clip(0)))
    amounts[~more] = 0
    np.testing.assert_allclose(amounts.sum(1), np.where(more, r-base, 0), atol=1e-10)
    return kind, amounts


def _requirements(full, sl, proxy):
    direct = full["target"][:, sl]
    start = (np.vstack((direct[:1], direct[:-1])) if proxy
             else full["start"][:, sl])
    side = np.sign(direct)
    target = np.abs(direct)
    demand = (target - (side*start).clip(0)).clip(0)

    def gap(path, field):
        needed = (target - (side*path[field][:, sl]).clip(0)).clip(0)
        return np.minimum(needed, demand).sum(1)

    return demand.sum(1), gap


def _compare(tables, tags, days, both, on, demand, sl, gap, path, control, proxy):
    a, b = path["book"], control["book"]
    kind, amounts = _reserves(a, b)
    dr = a[:, 0] - b[:, 0]
    same = np.max(abs(path["target"][:, sl] - control["target"][:, sl]), axis=1) <= EPS
    t, rt = gap(path, "target"), gap(control, "target")
    dt = t - rt
    stages = [("target", t, rt)]
    if not proxy:
        end, rend = gap(path, "marked"), gap(control, "marked")
        stages.append(("inventory", end, rend))
    den = float(demand[on].sum())
    any_worse = np.zeros_like(on)
    for stage, x, y in stages:
        delta = x - y
        worse = on & (delta > EPS)
        better = on & (delta < -EPS)
        any_worse |= worse
        peak = int(np.argmax(np.where(worse, delta, 0))) if worse.any() else None
        total = float(delta[worse].sum())
        label = dict(**tags, stage=stage)
        tables["cause_summary"].append(dict(
            **label, n=int(on.sum()), demand=den,
            gap_rate=float(x[on].sum()/den) if den else None,
            ref_gap_rate=float(y[on].sum()/den) if den else None,
            delta_sum=float(delta[on].sum()), worse=int(worse.sum()), better=int(better.sum()),
            worse_sum=total, better_sum=float(-delta[better].sum()),
            worse_1bp=int((on & (delta >= BP)).sum()), both_worse=int((both & worse).sum()),
            reserve_higher=int((worse & (dr > EPS)).sum()),
            reserve_equal=int((worse & (abs(dr) <= EPS)).sum()),
            reserve_lower=int((worse & (dr < -EPS)).sum()),
            both_zero=int((worse & (a[:, 0] <= EPS) & (b[:, 0] <= EPS)).sum()),
            target_worse=int((worse & (dt > EPS)).sum()),
            target_equal=int((worse & (abs(dt) <= EPS)).sum()),
            target_better=int((worse & (dt < -EPS)).sum()),
            same_targets=int((worse & same).sum()),
            target_sum=float(dt[worse].sum()),
            residual_sum=None if stage == "target" else float((delta-dt)[worse].sum()),
            peak_day=str(days[peak]) if peak is not None else "",
            peak=float(delta[peak]) if peak is not None else None,
            peak_share=float(delta[peak]/total) if peak is not None else None))
        for code, name in enumerate(BUCKETS):
            mask = worse & (kind == code)
            old, goal, idle = amounts[mask].sum(0)
            tables["cause_buckets"].append(dict(
                **label, bucket=name, n=int((on & (kind == code)).sum()),
                worse=int(mask.sum()), worse_1bp=int((mask & (delta >= BP)).sum()),
                worse_sum=float(delta[mask].sum()), excess_old=float(old),
                excess_goal=float(goal), excess_passive=float(idle)))
    boost = 12 if tags["leg"] == "crypto" else 11
    for i in np.flatnonzero(any_worse):
        tables["cause_days"].append(dict(
            **tags, day=str(days[i]), both=int(both[i]), demand=float(demand[i]),
            bucket=BUCKETS[kind[i]], reserve=float(a[i, 0]), ref_reserve=float(b[i, 0]),
            old=float(a[i, 3]), goal=float(a[i, 4]), passive=float(a[i, 6]),
            ref_old=float(b[i, 3]), ref_goal=float(b[i, 4]), ref_passive=float(b[i, 6]),
            excess_old=float(amounts[i, 0]), excess_goal=float(amounts[i, 1]),
            excess_passive=float(amounts[i, 2]), multiplier=float(a[i, boost]),
            ref_multiplier=float(b[i, boost]), same_targets=int(same[i]),
            target_gap=float(t[i]), ref_target_gap=float(rt[i]), target_delta=float(dt[i]),
            inventory_gap=None if proxy else float(end[i]),
            ref_inventory_gap=None if proxy else float(rend[i]),
            inventory_delta=None if proxy else float(end[i]-rend[i]),
            residual=None if proxy else float(end[i]-rend[i]-dt[i])))


def analyze(aux, data, keys):
    """按既有路径独立量测。缺少候选或共同对照的窗口跳过，不推补数据。"""
    tables = {name: [] for name in ("cause_summary", "cause_buckets", "cause_days", "cause_backlog")}
    keys = list(dict.fromkeys(keys))
    for cost in ("main", "stress"):
        for mode in ("normal", "fixed", "native"):
            paths = {k: data[cost, k, mode] for k in dict.fromkeys([BASE, RET, *keys])
                     if (cost, k, mode) in data}
            if BASE not in paths or RET not in paths or not any(k in paths for k in keys):
                continue
            n = len(paths[RET]["book"])
            days = aux["dates"][-n-1:-1]
            raw = aux[cost][-n-1:-1]
            gross = np.column_stack((abs(raw[:, :4]).sum(1), abs(raw[:, 4:]).sum(1)))
            rises = np.diff(gross, axis=0, prepend=gross[:1]) > 1e-10
            for k, path in paths.items():
                book = path["book"]
                if len(book) != n or not np.isfinite(book).all():
                    raise ValueError(f"Inconsistent book: {cost} {mode} {k}")
                np.testing.assert_allclose(book[:, 0], np.maximum(book[:, 3], book[:, 4])+book[:, 6],
                                           rtol=0, atol=1e-9)
                tags = dict(cost=cost, key=k, scenario=mode)
                tables["cause_backlog"].extend(_backlog(tags, days, book))
            for j, (leg, sl) in enumerate((("crypto", slice(0, 4)), ("V7", slice(4, 7)))):
                proxy = leg == "V7" and mode != "native"
                demand, gap = _requirements(paths[RET], sl, proxy)
                on = rises[:, j] & (demand > 1e-10)
                for k in keys:
                    if k not in paths:
                        continue
                    for ref in (BASE, RET):
                        tags = dict(cost=cost, key=k, scenario=mode, leg=leg, ref=ref)
                        _compare(tables, tags, days, rises.all(1), on, demand, sl, gap,
                                 paths[k], paths[ref], proxy)
    return tables
