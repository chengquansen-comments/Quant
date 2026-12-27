"""SV01 事后审核。事件只由 WX02 外尺和各成本下原 V7 独立净值定义。

第 i 行是收盘 i 到 i+1 的 V7 净贡献，以当期期初账户权益为分母。
窗内简单相加，跨事件等权。谷底后固定观察三期，即使期间已收复前高。
倍率低于 1 表示限制生效，覆盖只描述有无重叠，不能据此推断因果。
"""
import numpy as np


def _mean(rows, field):
    values = [row[field] for row in rows if row[field] is not None]
    return float(np.mean(values)) if values else None


def _drawdowns(nav):
    """WX22 的连续前高口径。相同前高取末次，相同谷底取首次。"""
    if not np.isfinite(nav).all() or np.any(nav <= 0):
        raise ValueError("V7 独立净值须为有限正数")
    log_nav = np.log(nav)
    peak = low = 0
    hit = None
    for i in range(1, len(nav) + 1):
        if i == len(nav) or log_nav[i] >= log_nav[peak] - 1e-12:
            if hit is not None:
                end = i if i < len(nav) else None
                yield peak, hit, low, end, float(1 - nav[low] / nav[peak])
            peak = low = i
            hit = None
        else:
            if nav[i] < nav[low]:
                low = i
            if hit is None and nav[i] <= .9 * nav[peak]:
                hit = i


def analyze(aux, data, primary, base):
    """对每条路径给出汇总，仅输出常态主方案及 J01 的逐事件明细。

    木按修复起点至第 21 期的两尺几何均价变化分组。回吐是成功组
    从起点累计至各期的最大贡献（含起点 0）减第 21 期累计贡献。
    原生子窗只接纳起点或原 V7 峰值也在窗内的事件，不拼接长窗损益。
    """
    dates = np.asarray(aux["dates"])
    market = np.asarray(aux["prices"]).mean(axis=1)
    length = len(dates) - 1
    if len(market) != len(dates) or not np.isfinite(market).all():
        raise ValueError("外尺与共同收盘不一致")
    draws = {}
    lookup = {}
    tables = {"wood_events": [], "recovery_events": []}
    for (cost, key, tag), path in data.items():
        if cost not in draws:
            nav = np.asarray(aux[cost + "_standalone"])
            if nav.shape != dates.shape:
                raise ValueError("独立 V7 净值缺失共同收盘")
            draws[cost] = list(_drawdowns(nav))
        v7 = path["legs"][:, 1]
        scale = path["sv"][:, 0]
        cut = scale < 1 - 1e-10
        scenario = tag.split("_match", 1)[0]
        left = length - len(v7)
        expected = min(94, length) if scenario == "native" else length
        if len(v7) != expected or len(cut) != expected:
            raise ValueError(f"{tag} 收益或倍率未对齐")
        ref = data.get((cost, base, scenario))
        if ref is None and scenario != "native":
            ref = data[cost, base, "normal"]
        paired = None if ref is None else ref["legs"][:, 1]
        if paired is not None and paired.shape != v7.shape:
            raise ValueError(f"{tag} 与 J01 不同窗")

        identity = dict(cost=cost, key=key, scenario=tag)
        wood, recovery = [], []
        for start in aux["repairs"]:
            if start < left or start + 21 > length:
                continue
            i = start - left
            curve = np.r_[0., np.cumsum(v7[i:i + 21])]
            market21 = float(np.expm1(market[start + 21] - market[start]))
            wood.append(dict(**identity, start=dates[start], day5=dates[start + 5],
                             day21=dates[start + 21], market21=market21, success=int(market21 > 0),
                             v7_5=curve[5], v7_21=curve[21], worst5=curve[:6].min(),
                             giveback21=curve.max() - curve[21],
                             cut5=int(cut[i:i + 5].any()), cut21=int(cut[i:i + 21].any())))

        for peak, hit, low, end, depth in draws[cost]:
            if peak < left:
                continue
            p, q = peak - left, low - left
            complete = low + 3 <= length
            current = float(v7[q:q + 3].sum()) if complete else None
            original = float(paired[q:q + 3].sum()) if complete and paired is not None else None
            recovery.append(dict(
                **identity, peak=dates[peak], first10=dates[hit], trough=dates[low],
                recovered=dates[end] if end is not None else None, depth=depth,
                cut_to_first10=int(cut[p:hit - left].any()), cut_decline=int(cut[p:q].any()),
                v7_decline=float(v7[p:q].sum()), day3=dates[low + 3] if complete else None,
                v7_3=current, base_3=original, recovery3=current - original if original is not None else None,
                cut3=int(cut[q:q + 3].any()) if complete else None))

        success = [r for r in wood if r["success"]]
        failed = [r for r in wood if not r["success"]]
        lookup[cost, key, tag] = dict(
            wood=_mean(success, "v7_5"), wood_n=len(success),
            wood_failed=_mean(failed, "v7_5"), wood_failed_n=len(failed),
            wood_worst5=_mean(wood, "worst5"), wood_21=_mean(success, "v7_21"),
            wood_giveback21=_mean(success, "giveback21"), wood_cut5=_mean(success, "cut5"),
            wood_failed_cut5=_mean(failed, "cut5"), decline_n=len(recovery),
            decline_cut=_mean(recovery, "cut_decline"), first10_cut=_mean(recovery, "cut_to_first10"),
            recovery3=_mean(recovery, "recovery3"),
            recovery_n=sum(r["recovery3"] is not None for r in recovery),
            recovery_cut3=_mean(recovery, "cut3"))
        if tag == "normal" and key in (primary, base):
            tables["wood_events"].extend(wood)
            tables["recovery_events"].extend(recovery)
    return lookup, tables
