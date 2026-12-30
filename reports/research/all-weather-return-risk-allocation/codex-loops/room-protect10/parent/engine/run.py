"""从冻结的七只 ETF 复权开收盘重建四个独立账户。运行 python -B run.py。"""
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
NAMES = {"fund": "全天候多资产增强基金", "SPY": "标普500买入持有",
         "60/40": "传统股债", "B0": "经典全天候"}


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
    # 股票和国债组合与经典全天候每月恢复固定资金权重。纯股票基准仅买一次。
    def fixed(w):
        return {t: (np.array(w), 0.) for t in by_tick}
    books = {"fund": by_tick, "SPY": {start-1: (np.eye(6)[0], 0.)},
             "60/40": fixed([.60,0,.40,0,0,0]), "B0": fixed([.30,.40,.15,.075,.075,0])}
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


def run(out):
    days, op, cl = prices()
    start = days.index(CFG["first_day"])
    books, guard, goals, risk, actions = plan(days,op,cl,start)
    n = len(days)-start
    assert len(goals)-1 == CFG["decision_months"] and n == CFG["nav_rows"]
    assert sum(row["attack"] for row in goals[:-1]) == CFG["attack_months"]
    assert sum(row["scale"]==.95 for row in goals[:-1]) == CFG["s95_expected"][0]
    dates=days[start:]
    rf=cl[start:,-1]/cl[start-1:-1,-1]-1
    combined=[dict(date=d) for d in dates]
    yearly, summary, trades, attribution = [], [], [], []
    checks={"input_price_hash":CFG["price_sha256"],"sessions":n,"decision_months":len(goals)-1,
            "attack_months":sum(x["attack"] for x in goals[:-1]),"accounts":{}}
    for k,book in books.items():
        rows, tx, error=replay(k,book,start,days,op,cl,guard)
        trades.extend(tx)
        ret=np.array([v["net_return"] for v in rows])
        dd=0.;peak=CAP
        for ri,d in zip(rows,combined):
            peak=max(peak,ri["nav"])
            d[k]=ri["nav"]
            d[k+"_return"]=ri["net_return"]
            d[k+"_drawdown"]=1-ri["nav"]/peak
        stat=risk_metrics(dates,ret,rf)
        span=((date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days+1)/365.2425
        fees=sum(v["fees"] for v in rows)
        summary.append(dict(key=k,name=NAMES[k],version=VERSIONS[k],
            **stat,end_usd=rows[-1]["nav"],fees_usd=fees,orders=len(tx),
            annual_turnover=sum(v["turnover"] for v in rows)/span,
            turnover_ex_initial=sum(v["turnover"] for v in rows[1:])/span))
        contribution=np.array([[v["pnl_"+s] for s in SYMBOLS] for v in rows])
        pnl_gap=abs(contribution.sum()-fees-(rows[-1]["nav"]-CAP))
        assert pnl_gap<1e-5
        checks["accounts"][k]=dict(max_daily_error_usd=error,total_pnl_error_usd=pnl_gap,orders=len(tx))
        for y in ["全期"]+sorted(set(d[:4] for d in dates)):
            ix=np.arange(n) if y=="全期" else np.flatnonzero([d.startswith(y) for d in dates])
            first,last=ix[0],ix[-1]
            opening=rows[first-1]["nav"] if first else CAP
            period_cost=sum(rows[i]["fees"] for i in ix)
            attribution.append(dict(key=k,year=y,begin_usd=opening,end_usd=rows[last]["nav"],
               **fields("pnl_",contribution[ix].sum(axis=0)),fee_usd=period_cost,
               **fields("contribution_",contribution[ix].sum(axis=0)/opening),cost_share=-period_cost/opening))
            if y!="全期":
                yearly.append(dict(key=k,name=NAMES[k],year=y,**risk_metrics(dates[first:last+1],ret[ix],rf[ix])))
        if k=="fund":
            holdings=rows
    out.mkdir(exist_ok=True,parents=True)
    for name,content in [("summary",summary),("annual",yearly),("attribution",attribution),
            ("daily_nav",combined),("room_holdings",holdings),("transactions",trades),
            ("monthly_targets",goals),("risk_contributions",risk),("signal_steps",actions)]:
        save(out/(name+".csv"),content)
    (out/"verification.json").write_text(json.dumps(checks,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    for row in summary:
        print(f"{row['key']:8} CAGR {row['cagr']:.4%}  MDD {row['max_drawdown']:.4%}  USD {row['end_usd']:,.2f}")
    print(f"{n} trading days. Ledgers checked. Files in {out}")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description="全天候增强基金离线复算")
    parser.add_argument("--out",type=Path,default=BASE/"results",help="输出目录")
    run(parser.parse_args().out)

