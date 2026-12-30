"""仅复核已成交的主成本账本。分段标签全部事后构造，不进入策略。"""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
ASSETS = "SPY TLT IEF GLD DBC QQQ BIL".split()
REF = "L02c"


def read(path):
    return pd.read_csv(path, float_precision="round_trip")


def check(ok, note):
    if not ok:
        raise ValueError(note)


def same(x, y, tol=1e-10):
    np.testing.assert_allclose(x, y, atol=tol, rtol=0.0)


def spans(mask):
    return np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0])).reshape(-1, 2)


def link(pnl, initial):
    """在每个毛收益子段内，用 log(1+r)/r 链接各腿的简单收益。"""
    ret = pnl / initial[:, None]
    total = ret.sum(axis=1)
    log = np.log1p(total)
    factor = np.divide(log, total, out=np.ones_like(total), where=total != 0)
    return log, ret * factor[:, None]


def inventory(frame, dates, overnight, intra):
    check(np.array_equal(frame.date.to_numpy(), dates), "日账日期或排序不一致")
    close = frame.nav.to_numpy()
    fee = frame.fee.to_numpy()
    weights = frame[ASSETS].to_numpy()
    pre = np.r_[100000., close[:-1]]
    same(weights.sum(1), 1.)
    amount = weights * close[:, None]
    prior = np.vstack([np.eye(7)[-1] * pre[0], amount[:-1]])
    night = prior * (overnight - 1.)
    opening = pre + night.sum(1)
    after = opening - fee
    # 由收盘持仓和同日开收盘之比反推成交后的证券和储备价值。
    after_legs = amount / intra
    daytime = amount - after_legs
    check(np.all(after > 0.) and fee.min() >= 0., "开盘清算值或费用无效")
    same(after_legs.sum(1), after, 1.e-6)
    same(night + daytime, frame[["pnl_" + s for s in ASSETS]].to_numpy(), 1.e-6)
    between, overnight_legs = link(night, pre)
    intraday, intraday_legs = link(daytime, after)
    cost = np.log1p(-fee / opening)
    net = np.log(close / pre)
    same(between + cost + intraday, net)
    return dict(close=close, pre=pre, opening=opening, after=after, fee=fee,
                overnight=between, intraday=intraday, cost=cost, net=net,
                overnight_legs=overnight_legs, intraday_legs=intraday_legs)


def decompose(book, shadow, start, end):
    """[start, end) 为降仓后的持有日索引。end 开盘恢复，含该笔费用。"""
    n = len(shadow["close"])
    stop = min(n, end + 1)
    night = slice(start + 1, stop)
    day = slice(start, end)
    charges = slice(start, stop)
    exit_nav = book["after"][end] if end < n else book["close"][-1]
    event_log = np.log(exit_nav / book["opening"][start])
    fee_log = book["cost"][charges].sum()
    gross = np.r_[book["intraday"][day], book["overnight"][night]]
    ref = np.r_[shadow["intraday"][day], shadow["overnight"][night]]
    exposure = book["intraday_legs"][day].sum(0) + book["overnight_legs"][night].sum(0)
    same(gross.sum() + fee_log, event_log)
    same(exposure.sum() + fee_log, event_log)
    return dict(net=event_log, fees=book["fee"][charges].sum(), cost=fee_log, legs=exposure,
                down=gross[ref < 0].sum(), up=gross[ref > 0].sum(), flat=gross[ref == 0].sum())


def cycle(key, book, shadow, d, decisions, left, end, index, levels, next_left):
    n = len(d)
    complete = left > 0 and end < n
    current = decompose(book, shadow, left, end)
    parent = decompose(shadow, shadow, left, end)
    delta = current["net"] - parent["net"]
    # 两类损益分解相互平行，不能把七资产收益与方向拆分再次相加。
    diff = {x: current[x] - parent[x] for x in ("down", "up", "flat", "legs", "cost")}
    same(diff["down"] + diff["up"] + diff["flat"] + diff["cost"], delta)
    same(diff["legs"].sum() + diff["cost"], delta)
    signal = decisions[left]
    stop = min(n, end + 1)
    trough_series = np.r_[shadow["opening"][left], shadow["close"][left:end]]
    if end < n:
        trough_series = np.r_[trough_series, shadow["opening"][end]]
    trough = int(np.argmin(trough_series))
    day_trough = d[left] if trough == 0 else d[min(left + trough - 1, n - 1)]
    starts_year = int(d[left][:4] != signal[:4])
    # 以母本最低的保护期收盘或两端开盘作事后分段，边界净值只出现一次。
    def trough_leg(path):
        marks=np.r_[path["opening"][left], path["close"][left:end]]
        if end<n:
            marks=np.r_[marks,path["opening"][end]]
        return np.log(marks[trough]/marks[0])
    to_trough=trough_leg(book)-trough_leg(shadow)
    after_trough=delta-to_trough
    low_kind = "entry_open" if trough==0 else "exit_open" if end<n and trough==end-left+1 else "close"
    header = dict(key=key, ref=REF, num=index, signal=signal, entry=d[left], last=d[end-1],
                  recovery_signal=decisions[end] if end < n else "",
                  exit=d[end] if end < n else "", days=end-left, complete=int(complete),
                  left_cut=int(left == 0), right_cut=int(end == n), opens_new_year=starts_year,
                  crosses_year=int(signal[:4] != d[stop-1][:4]), max_level=int(levels[left:end].max()),
                  prior5=np.expm1(shadow["net"][left-5:left].sum()) if left >= 5 else None,
                  own_prior5=np.expm1(book["net"][left-5:left].sum()) if left >= 5 else None,
                  gap=np.expm1(shadow["overnight"][left]),
                  own_gap=np.expm1(book["overnight"][left]),
                  trough=day_trough, trough_kind=low_kind, to_trough_log=to_trough,
                  after_trough_log=after_trough, worst_since_entry=trough_series[trough]/trough_series[0]-1,
                  ref_return=np.expm1(parent["net"]), own_return=np.expm1(current["net"]),
                  delta_return=np.expm1(current["net"])-np.expm1(parent["net"]),
                  relative_wealth=np.expm1(delta), down_log=diff["down"], up_log=diff["up"],
                  flat_log=diff["flat"], fee_log=diff["cost"], net_log=delta,
                  own_fees_usd=current["fees"], ref_fees_usd=parent["fees"],
                  entry_fee_usd=book["fee"][left],
                  exit_fee_usd=book["fee"][end] if end < n else None,
                  own_bill_log=current["legs"][-1], ref_bill_log=parent["legs"][-1],
                  **{s+"_log": val for s, val in zip(ASSETS,diff["legs"])})
    if end < n:
        after = min(n, end + 5)
        y = shadow["close"][end:after]/shadow["after"][end] - 1.
        a = book["close"][end:after]/book["after"][end] - 1.
        header.update(recovery_n=after-end, recovery5=y[-1] if len(y)==5 else None,
                      own_recovery5=a[-1] if len(a)==5 else None,
                      post5_log=(np.log1p(a[-1])-np.log1p(y[-1])) if len(y)==5 else None,
                      post5_worst=y.min() if len(y)==5 else None,
                      lower_low5=int(shadow["close"][end:after].min() < trough_series[trough]) if len(y)==5 else None,
                      recut5=int(next_left < after) if len(y)==5 else None,
                      recut20=int(next_left < end+20) if (end+20<=n or next_left<n) else None)
    else:
        header.update(recovery_n=0, recovery5=None, own_recovery5=None, post5_log=None,
                      post5_worst=None, lower_low5=None, recut5=None, recut20=None)
    # 前 5 日与入场隔夜是诊断，不重计入事件。净对数分解应跨越首尾手续费。
    exact = np.log((book["after"][end] if end<n else book["close"][-1])/book["pre"][left])
    same(exact,book["overnight"][left]+current["net"])
    return header

def summary(key, rows, book, reference, total_log):
    data = pd.DataFrame(rows)
    completed = data[data.complete==1]
    gains = completed.net_log
    best = completed.loc[gains.idxmax()] if len(gains) and gains.max()>0 else None
    best_log = best.net_log if best is not None else 0.
    def alive():
        return completed.entry.str[:4].nunique() if len(completed) else 0
    pieces = {s:completed[s].sum() for s in ["down_log","up_log","flat_log","fee_log","BIL_log"]}
    net = data.net_log.sum()
    after = completed[completed.recovery_n==5]
    check(abs((book["net"]-reference["net"]).sum()-total_log)<1.e-9,"全期相对净值不闭合")
    return dict(key=key, ref=REF, path_type=data.path_type.iat[0], episodes=len(data), complete=len(completed),
                switch_events=int(completed.source_switch.sum()),
                switch_log=completed.loc[completed.source_switch==1,"net_log"].sum(),
                complete_years=alive(), left_cut=data.left_cut.sum(), right_cut=data.right_cut.sum(),
                protected_days=data.days.sum(), positive=(gains>1.e-12).sum(), negative=(gains<-1.e-12).sum(),
                flat=(gains.abs()<=1.e-12).sum(), **pieces, complete_log=gains.sum(), net_log=net,
                to_trough_log=completed.to_trough_log.sum(),after_trough_log=completed.after_trough_log.sum(),
                mean_delta=completed.delta_return.mean(), median_delta=completed.delta_return.median(),
                prior5=completed.prior5.mean(), gap=completed.gap.mean(),
                ref_win_after_cut=(completed.ref_return>0).sum(),
                own_fees_usd=completed.own_fees_usd.sum(),ref_fees_usd=completed.ref_fees_usd.sum(),
                best_event=best.entry if best is not None else "",
                best_log=best_log, complete_ex_best_log=gains.sum()-best_log,
                top_share=best_log/gains[gains>0].sum() if best_log else None,
                post5_n=len(after), recovery5=after.recovery5.mean(), own_recovery5=after.own_recovery5.mean(),
                lower_low5=after.lower_low5.sum(), recut5=after.recut5.sum(),
                all_log=total_log, outside_log=total_log-net, all_ex_best_log=total_log-best_log)


def main(out, root=ROOT):
    px = read(root/"parent/engine/data/etf_prices.csv")
    frame = read(out/"ledger.csv.gz")
    states = read(out/"states.csv.gz")
    opening = px[["open_"+s for s in ASSETS]].to_numpy()
    closing = px[["close_"+s for s in ASSETS]].to_numpy()
    by_account = {k:v for k,v in frame.groupby("key",sort=False)}
    dates = by_account[REF].date.to_numpy()
    start = px.date.tolist().index(dates[0])
    n = len(dates)
    check(start>0 and np.array_equal(px.date.to_numpy()[start:],dates),"价格与主账户时钟不一致")
    decisions = px.date.to_numpy()[start-1:-1]
    check(decisions[-1]=="2026-11-27" and dates[-1]=="2026-11-30","冻结日历终点不符")
    overnight = opening[start:]/closing[start-1:-1]
    intra = closing[start:]/opening[start:]
    def build(key):
        return inventory(by_account[key], dates, overnight, intra)
    base, p06 = build(REF), build("P06")
    observed = {}
    selected = None
    for key, g in states.groupby("key", sort=False):
        if key in ("SHAM","S09d",REF) or not g.new_level.gt(0).any():
            continue
        check(np.array_equal(g.decision.to_numpy(),decisions),str(key)+" 信号日历不一致")
        z = g.new_level.to_numpy()
        if key.startswith("S10"):
            if selected is None:
                selected = read(out/"selection.csv").set_index(["key","year"],verify_integrity=True)["selected"]
            src = np.array([selected.at[(key,int(day[:4]))] for day in dates])
            check(not pd.isna(src).any(),"缺少滚动策略当期来源")
        else:
            src=np.repeat(key,n)
        observed[key]=(z,spans(z>0),src)
    check("P06" in observed,"缺少 P06 状态")
    p06_level, p06_events,_ = observed["P06"]
    result=[];reports=[];paired=[]
    for key,(levels,segs,src) in observed.items():
        data=build(key)
        total=np.log(data["close"][-1]/base["close"][-1])
        scope=[];occupied=np.zeros(n,bool)
        for j,(left,end) in enumerate(segs):
            start_next=segs[j+1,0] if j+1<len(segs) else n
            check(end<start_next or end==n,"保护日期重叠")
            check(not occupied[left:end+1].any(), "同一笔费用不可分摊两次")
            occupied[left:end+1]=True
            record=cycle(key,data,base,dates,decisions,left,end,j+1,levels,start_next)
            # 若年初选中已在保护中的来源，档位来自该日来源。切换及底仓变化不能归于纯保护。
            prior_source = src[left-1] if left else ""
            changes = src[max(0,left-1):end+1]
            record.update(path_type="annual_choice" if key.startswith("S10") else
                          "scaled_base" if key.startswith("S09") else "overlay",
                          pre_source=prior_source, entry_source=src[left],
                          exit_source=src[end] if end<n else "",
                          source_switch=int((changes[1:]!=changes[:-1]).any()))
            if record["complete"] and record["net_log"]>0.:
                record["ex_wealth"]=np.expm1(total-record["net_log"])
            else:
                record["ex_wealth"]=None
            scope.append(record)
        reports.append(summary(key,scope,data,base,total))
        result.extend(scope)
        for j,(left,end) in enumerate(p06_events):
            following=p06_events[j+1,0] if j+1<len(p06_events) else n
            rec=cycle(key,data,base,dates,decisions,left,end,j+1,p06_level,following)
            p06_log=decompose(p06,base,left,end)["net"]
            rel=np.log1p(rec["own_return"])-p06_log
            paired.append(dict(key=key, event=j+1, entry=dates[left],exit=rec["exit"],
                           complete=rec["complete"],days=end-left, active_overlap=int((levels[left:end]>0).sum()),
                           vs_L02c_log=rec["net_log"], vs_P06_log=rel,
                           vs_P06_return=rec["own_return"]-np.expm1(p06_log),
                           vs_P06_wealth=np.expm1(rel)))
    cases=pd.DataFrame(result)
    summary_frame=pd.DataFrame(reports)
    check(not cases.duplicated(["key","entry"]).any(),"事件重复")
    same(cases.net_log, cases.down_log+cases.up_log+cases.flat_log+cases.fee_log)
    same(cases.net_log,cases.to_trough_log+cases.after_trough_log)
    same(cases.net_log,cases[[s+"_log" for s in ASSETS]].sum(axis=1)+cases.fee_log)
    same(summary_frame.complete_log,summary_frame.down_log+summary_frame.up_log+summary_frame.flat_log+summary_frame.fee_log)
    for name,content in [("cases",cases),("summary",summary_frame),("paired",pd.DataFrame(paired))]:
        content.to_csv(out/("episode_"+name+".csv"),encoding="utf-8-sig",index=False)
    print("PASS",len(reports),"accounts",len(cases),"episodes",len(paired),"paired rows")
    return cases,summary_frame


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out", type=Path,default=ROOT/"evidence")
    main(parser.parse_args().out)

