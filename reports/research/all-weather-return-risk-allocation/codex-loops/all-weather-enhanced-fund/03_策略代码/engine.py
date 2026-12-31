"""风险平价母本、四个比较账户与收益指标。"""
import argparse
import csv
import hashlib
import json
from datetime import date
from pathlib import Path
import numpy as np
from strategy import SYMBOLS, returns, shadow_portfolio, commodity_guard, signal, settle, euler, covariance

BASE = Path(__file__).resolve().parent
CFG = json.loads((BASE / "protocol.json").read_text(encoding="utf8"))
VERSIONS = CFG["strategies"]
CAP = CFG["capital"]
FEE = CFG["cost_one_side"]
RULES = CFG["parameters"]
NAMES = {"fund": "全天候增强基金", "SPY": "标普500买入持有",
         "60/40": "传统股债"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, records):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def fields(prefix, x):
    return dict(zip([prefix+k for k in SYMBOLS], x))


def prices():
    file = BASE / "data/etf_prices.csv"
    if digest(file) != CFG["price_sha256"]:
        raise ValueError("行情文件校验失败，请使用原始随附数据")
    with file.open(encoding="utf8") as f:
        q = list(csv.DictReader(f))
    days = [x["date"] for x in q]
    op, cl = [np.array([[float(x[k+"_"+s]) for s in SYMBOLS] for x in q]) for k in ("open", "close")]
    assert days == sorted(set(days)) and days[-1] == CFG["end_day"]
    assert np.isfinite(op).all() and np.isfinite(cl).all() and min(op.min(), cl.min()) > 0
    return days, op, cl


def plan(days, op, cl, start):
    # 输入末日为已知完整月末。最后一行仅计算下一月建仓目标，不计入回测。
    ends = np.array([a[:7] != b[:7] for a, b in zip(days, days[1:])] + [True])
    marks = np.flatnonzero(ends & (np.arange(len(days)) >= start-1))
    guard = commodity_guard(cl[:, 4], RULES["ma"])
    sleeve = shadow_portfolio(op, cl, ends)
    sr, mr = returns(sleeve), returns(cl)
    goals, risks, adjustments = [], [], []
    by_tick = {}
    for t in marks:
        y, rc, info, diag = signal(t, sleeve, sr, mr, guard[t], RULES)
        live = t+1 < len(days)
        key = dict(signal_date=days[t], execution_date=days[t+1] if live else "2026-12-01",
                   included=int(live), version=VERSIONS["fund"])
        goals.append(dict(**key, **info, **fields("w_", y)))
        risks.append(dict(**key, **fields("RC_",rc), equity_nonbill=info["chosen_rc"],
                          forecast_vol=info["forecast_vol"]))
        adjustments.append(dict(**key, **diag))
        if live:
            by_tick[t] = (y[:-1], info["pre_guard_DBC"])
    # 传统股债组合每月恢复固定资金权重。纯股票基准仅买一次。
    def fixed(w):
        return {t: (np.array(w), 0.) for t in by_tick}
    books = {"fund": by_tick, "SPY": {start-1: (np.eye(6)[0], 0.)},
             "60/40": fixed([.60,0,.40,0,0,0])}
    return books, guard, goals, risks, adjustments


def replay(k, book, start, days, op, cl, guard):
    units = np.zeros(6)
    nav = bill = float(CAP)
    held = np.zeros(6)
    opening_dbc = 0.
    records, trades = [], []
    err = 0.
    for t in range(start, len(days)):
        last = t-1
        old = nav
        buy_price = op[t,:6]
        sell_close = cl[t,:6]
        # 上个收盘确定目标和股数。真实买入额仍受次开盘的可用资金限制。
        purpose = None
        if last in book:
            target, opening_dbc = book[last]
            purpose = "建仓" if t == start else "月末再平衡"
            desired = old * target / cl[last,:6]
        elif k == "fund" and guard[last] != guard[last-1] and opening_dbc > 0:
            # 月内仅变更商品，股票和其他资产股数不变。
            desired = units.copy()
            if guard[last]:
                target_dbc = min(held[4], opening_dbc * RULES["commodity_haircut"])
                purpose = "商品减仓"
            else:
                target_dbc = held[4] + max(0., min(opening_dbc-held[4],
                    RULES["capital_caps"][3]-held[4], 1.-held.sum()))
                purpose = "商品恢复"
            desired[4] = old * target_dbc / cl[last,4]

        overnight = bill * (op[t,-1]/cl[last,-1]-1)
        bill += overnight
        pnl = units * (buy_price-cl[last,:6])
        fees = turnover = 0.
        if purpose:
            if k == "SPY":
                desired = (bill / buy_price) * np.eye(6)[0]
            new, bill, turnover, fees = settle(units,bill,desired,buy_price,FEE)
            delta = new - units
            money = delta * buy_price
            if purpose.startswith("商品"):
                assert np.max(abs(np.delete(delta, 4))) < 1e-10
            assert abs((np.abs(money).sum()+abs(money.sum()))-turnover) < 1e-7
            trades.append(dict(key=k, signal_date=days[last], execution_date=days[t],
                reason=purpose, turnover_usd=turnover, fee_usd=fees, 
                **fields("delta_usd_", np.r_[money,-money.sum()]),
                **fields("delta_units_",np.r_[delta,(-money.sum()-fees)/op[t,-1]])))
            units = new

        intraday = bill * (cl[t,-1]/op[t,-1]-1.)
        bill += intraday
        pnl += units * (sell_close-buy_price)
        nav = float(bill + units @ sell_close)
        held = units*sell_close/nav
        carry = overnight + intraday
        err = max(err, abs(nav-old-pnl.sum()-carry+fees))
        assert nav>0 and bill>=0 and min(units)>=0 and err<1e-7
        assert abs(held.sum()+bill/nav-1)<1e-10
        records.append(dict(date=days[t], nav=nav, net_return=nav/old-1,
            turnover=turnover/old, fees=fees, guard=int(guard[last]),
            **fields("w_",np.r_[held,bill/nav]), **fields("pnl_",np.r_[pnl,carry])))
    assert abs(sum(t["fee_usd"] for t in trades)-sum(r["fees"] for r in records))<1e-7
    return records, trades, err


def risk_metrics(dates, ret, rf):
    years = ((date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days+1)/365.2425
    v = np.r_[1., np.cumprod(1.+ret)]
    dd = 1-v/np.maximum.accumulate(v)
    e = ret-rf
    downside = np.sqrt(np.mean(np.minimum(e,0.)**2))
    ann = np.expm1(np.log1p(ret).sum()/years)
    deepest = np.argmax(dd)
    peak = np.argmax(v[:deepest+1])
    recovered = np.flatnonzero(v[deepest:]>=v[peak])
    return dict(first=dates[0], last=dates[-1], days=len(ret), return_total=v[-1]-1,
        cagr=ann,volatility=np.std(ret,ddof=1)*np.sqrt(252),
        max_drawdown=dd.max(),sortino=e.mean()*np.sqrt(252)/downside,
        calmar=ann/dd.max() if dd.max()>0 else None,
        sharpe=e.mean()*np.sqrt(252)/np.std(e,ddof=1),
        daily_es95=-np.sort(ret)[:int(np.ceil(.05*len(ret)))].mean(),
        peak_date=dates[peak-1] if peak else "期初",
        trough_date=dates[deepest-1] if deepest else "期初",
        recovered_date=dates[deepest+recovered[0]-1] if len(recovered) else "未恢复")



