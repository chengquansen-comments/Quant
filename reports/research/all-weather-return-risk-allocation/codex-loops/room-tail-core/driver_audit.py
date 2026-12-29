"""用现有主成本日账本复核尾部损失、重叠来源和前收仓位。不生成交易信号。"""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
ASSETS = "SPY TLT IEF GLD DBC QQQ BIL".split()
KEYS = "ROOM FIRST FULL WALK H-BASE H-FIX H-ROLL H-KEEP M-ROLL".split()
METRICS = ASSETS + ["fee"]


def account(ledger, key, dates):
    frame = ledger.loc[ledger.key == key]
    if frame.date.tolist() != dates:
        raise ValueError(f"{key} 缺少共同交易日或顺序错误")
    nav = frame.nav.to_numpy()
    prev = np.r_[100000.0, nav[:-1]]
    w = frame[ASSETS].to_numpy()
    if not (np.all(nav > 0.) and np.all(w >= -1e-9) and np.all(frame.fee >= 0.)):
        raise ValueError(f"{key} 非法权益、仓位或费用")
    np.testing.assert_allclose(w.sum(axis=1), 1., rtol=0, atol=1e-9)
    prior = np.vstack((np.eye(7)[-1], w[:-1]))
    pnl = np.column_stack((frame[["pnl_" + a for a in ASSETS]], -frame.fee))
    losses = -pnl / prev[:, None] * 10000.
    total = 10000. * (1. - nav / prev)
    np.testing.assert_allclose(losses.sum(axis=1), total, rtol=0, atol=1e-7)
    equity = losses[:, 0] + losses[:, 5]
    joint = (equity > 0.) & (losses[:, 3] > 0.) & (losses[:, 4] > 0.)
    return total, losses, prior, joint


def cuts(year):
    yield "full", year >= 2008
    yield "since2022", year >= 2022
    for y in range(2014, 2027):
        yield f"train_{y}", (year >= y-5) & (year < y)


def split_period(year):
    yield "all", np.ones(len(year), bool)
    for y in np.unique(year):
        yield str(y), year == y
    for tag, low, high in [("2008-15", 2008, 2015), ("2016-20", 2016, 2020),
                           ("2021-end", 2021, 2026)]:
        yield tag, (year >= low) & (year <= high)


def audit(ledger, dates):
    books = {k: account(ledger, k, dates) for k in KEYS}
    ds = np.array(dates)
    years = ds.astype("U4").astype(int)
    rows, days = [], []
    for window, mask in cuts(years):
        period_idx = np.flatnonzero(mask)
        size = len(period_idx)
        k_tail = int(np.ceil(.05 * size))
        # 同损失按日期升序，选择集合再按日期排列。
        tails = {k: np.sort(period_idx[np.argsort(-v[0][period_idx],
                            kind="stable")[:k_tail]]) for k, v in books.items()}
        first = tails["FIRST"]
        for key, (total, legs, w, joint) in books.items():
            own = tails[key]
            own_es = total[own].mean()
            for basis, ix in [("own", own), ("FIRST", first)]:
                selection = total[ix]
                overlap = np.isin(ix, first) & np.isin(ix, own)
                avg = selection.mean()
                if avg > own_es + 1e-9:
                    raise ArithmeticError("同窗参照日损失超过自身最差日均值")
                tag = dict(key=key, window=window, tail=basis)
                block = dict(**tag, start=ds[period_idx[0]], end=ds[period_idx[-1]],
                             sessions=size, tail_n=k_tail)
                days.append(pd.DataFrame(dict(**tag, date=ds[ix], year=years[ix],
                    in_both=overlap.astype(int), common=joint[ix].astype(int),
                    first_common=books["FIRST"][3][ix].astype(int),
                    loss_bp=selection, first_loss_bp=books["FIRST"][0][ix],
                    equity_bp=legs[ix, 0]+legs[ix, 5], bonds_bp=legs[ix, 1]+legs[ix, 2],
                    **{"loss_"+s+"_bp": legs[ix, j] for j, s in enumerate(METRICS)},
                    **{"pre_"+s: w[ix, j] for j, s in enumerate(ASSETS)})))
                calendar = years[ix]
                by_year, by_phase = [], []
                for period, active in split_period(calendar):
                    j = ix[active]
                    if not len(j):
                        continue
                    common = j[joint[j]]
                    share = total[j].sum()/k_tail
                    common_bp = total[common].sum()/k_tail
                    marginal = legs[j].sum(axis=0)/k_tail
                    before = w[j].mean(axis=0)
                    rows.append(dict(**block, period=period, days=len(j),
                        in_both=int(overlap[active].sum()), loss_bp=share,
                        first_loss_bp=books["FIRST"][0][j].sum()/k_tail,
                        common_days=len(common), common_bp=common_bp,
                        common_share=common_bp/avg if avg else np.nan,
                        equity_bp=marginal[0]+marginal[5], bonds_bp=marginal[1]+marginal[2],
                        pre_equity=before[0]+before[5], pre_bonds=before[1]+before[2],
                        **dict(zip(["loss_"+s+"_bp" for s in METRICS], marginal)),
                        **dict(zip(["pre_"+s for s in ASSETS], before))))
                    if period != "all":
                        (by_year if period.isdecimal() else by_phase).append(share)
                np.testing.assert_allclose([sum(by_year),sum(by_phase)], avg, rtol=0, atol=1e-8)
    return pd.DataFrame(rows), pd.concat(days, ignore_index=True)


def main(out):
    ledger = pd.read_csv(out/"ledger.csv.gz", float_precision="round_trip")
    dates = ledger.loc[ledger.key == "FIRST", "date"].tolist()
    if len(dates) != 4654 or dates != sorted(set(dates)) or dates[0] != "2008-06-02" or dates[-1] != "2026-11-30":
        raise ValueError("主账本交易日或边界不符")
    windows, days = audit(ledger, dates)
    windows.to_csv(out/"driver_windows.csv", index=False, encoding="utf-8-sig")
    days.to_csv(out/"driver_days.csv.gz", index=False,
                compression={"method":"gzip", "mtime":0})
    print(f"PASS {len(KEYS)} 户，{len(windows)} 条分解，{len(days)} 条尾日明细")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT/"evidence")
    main(parser.parse_args().out)
