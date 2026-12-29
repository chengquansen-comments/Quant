"""独立核账。读取已完成的 CSV，不导入策略、回放器或报告生成器，不写入文件。"""
import argparse
from datetime import date
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
NAMES = ["SPY", "TLT", "IEF", "GLD", "DBC", "QQQ", "BIL"]
ANCHORS = ("ROOM", "FIRST")
METRICS = ["cagr", "max_drawdown", "daily_es95", "sharpe", "sortino", "calmar"]
CAPITAL = 100_000.
FEE = 0.001
DOLLAR = 1.e-5
TOL = 2.e-9
DIGESTS = {
    "parent/engine/data/etf_prices.csv": "1b8dcc92a3f2b816fe107ec9c3615974abc0649ea0598a57b30281f836570a7c",
    "versions.csv": "38d052b6dcbbc3a3ee6725ad3f50d069fc08112eaca9c8160355518f59c151bf",
    "anchors_results.csv": "0dd340c8db26cf7056b5706e716b13c4bd7edc7fea230d9a33793bd57300357a",
    "anchors_returns.csv": "e09cdee6f5f07b1f81c6a83c27eea8d32168e2f48c9e003eb1df10d77b6b3e01",
    "anchors_targets.csv": "f7615d8065a638b79e02ef1cf0fb9184585de263450369fda27a4ec596cf6a7d",
}


def read(file):
    return pd.read_csv(file, float_precision="round_trip", encoding="utf-8-sig")


def require(test, msg):
    if not test:
        raise AssertionError(msg)


def same(x, y, msg, tol=TOL):
    np.testing.assert_allclose(x, y, rtol=0, atol=tol, equal_nan=False, err_msg=msg)


def metrics(net, rf, years):
    daily = net[1:] / net[:-1] - 1.
    gain = (net[-1] / net[0]) ** (1. / years) - 1.
    dd = (1. - net / np.maximum.accumulate(net)).max()
    es = -np.sort(daily)[:int(np.ceil(len(daily) * .05))].mean()
    excess = daily - rf
    sp = np.sqrt(252.) * excess.mean() / excess.std(ddof=1)
    so = np.sqrt(252.) * excess.mean() / np.sqrt(np.mean(np.minimum(excess, 0.)**2))
    return np.array([gain, dd, es, sp, so, gain / dd])


def verify_targets(key, trg, month, signals, cov, anchor, limit, haircut):
    tag = str(key) + " "
    require(trg.signal.tolist() == signals, tag+"月末信号日期错误")
    require(month.signal.tolist() == signals, tag+"月末整组订单不完整")
    w = trg[NAMES].to_numpy()
    pre = trg.raw_DBC.to_numpy()
    require(np.isfinite(w).all() and w.min() >= -TOL, tag+"资金目标有空头或缺失")
    same(w.sum(axis=1), 1., tag+"目标未全额分配")
    require((w[:, 0]+w[:, 5]).max() <= .65+TOL and (w[:, 1]+w[:, 2]).max() <= .65+TOL,
            tag+"股票或国债合计超限")
    require(w[:, 3].max() <= .30+TOL and pre.max() <= .30+TOL and pre.min() >= -TOL,
            tag+"黄金或保护前商品超限")
    same(w[:, 4], pre*haircut, tag+"商品保护后目标")
    reserve = trg["keep"].to_numpy() if "keep" in trg else np.zeros(len(trg))
    require((w[:, 6] - (pre - w[:, 4]) - reserve).min() >= -1.e-8, tag+"商品回补或战略储备被挪用")
    raw = w * np.einsum("tij,tj->ti", cov, w)
    require((raw[:, :-1].sum(axis=1) > 0).all(), tag+"股票风险分母无效")
    rc = (raw[:, 0]+raw[:, 5]) / raw[:, :-1].sum(axis=1)
    same(rc, trg.stock_rc.to_numpy(), tag+"股票风险贡献")
    same(limit, trg.limit.to_numpy(), tag+"原当月上限被更改")
    require((rc-limit).max() <= TOL+1.e-12, tag+"股票风险贡献超限")
    if key in ANCHORS:
        cols = NAMES + ["raw_DBC", "stock_rc", "limit"]
        same(trg[cols].to_numpy(), anchor[anchor.key==key][cols].to_numpy(), tag+"锚点目标")
    return float((rc-limit).max())


def account(key, book, tx, nav, over, intra, dates, targets):
    tag = str(key) + " "
    require(book.date.tolist() == dates, tag+"日账本日期")
    same(book.nav.to_numpy(), nav, tag+"净值表", DOLLAR)
    w = book[NAMES].to_numpy()
    require(np.isfinite(w).all() and w.min() >= -1.e-10, tag+"收盘账本出现负库存")
    same(w.sum(axis=1), 1., tag+"收盘权重不守恒")
    require(tx.execution.is_unique and tx.execution.is_monotonic_increasing, tag+"订单未按日合并")
    values = tx[NAMES].to_numpy()
    same(values.sum(axis=1), 0., tag+"调拨净额", DOLLAR)
    same(np.abs(values).sum(axis=1), tx.turnover.to_numpy(), tag+"成交额", DOLLAR)
    same(tx.turnover.to_numpy()*FEE, tx.fee.to_numpy(), tag+"主费率", DOLLAR)
    require(set(tx.kind) <= {"month", "guard", "overlay", "joint"}, tag+"未知交易类型")
    for kind, allowed in [("guard", {4, 6}), ("overlay", {0, 5, 6}), ("joint", {0, 4, 5, 6})]:
        restricted = [j for j in range(7) if j not in allowed]
        same(values[tx.kind.to_numpy()==kind][:, restricted], 0., tag+kind+"触及不许可资产", 1.e-7)
    daily = tx.set_index("execution")[NAMES+["fee","turnover"]].reindex(dates, fill_value=0.)
    fee = daily.fee.to_numpy()
    prev = np.r_[CAPITAL, nav[:-1]]
    same(fee, book.fee.to_numpy(), tag+"逐日扣费", DOLLAR)
    same(daily.turnover.to_numpy(), prev*book.turnover.to_numpy(), tag+"换手分母", DOLLAR)
    # 使用前收库存逐腿核对隔夜损益，按当日开盘成交额调整，费用由短债账户承担。
    closing = nav[:, None]*w
    prior = np.vstack([np.r_[np.zeros(6), CAPITAL], closing[:-1]])
    before = prior*over
    # 月末目标以昨收净值和昨收价格定股数。先卖后买，现金不足时允许同比缩买。
    month = tx[tx.kind=="month"]
    ix = pd.Index(dates).get_indexer(month.execution)
    requested = prev[ix,None]*targets[NAMES[:6]].to_numpy()*over[ix,:6] - before[ix,:6]
    actual = month[NAMES[:6]].to_numpy()
    same(np.minimum(actual,0.),np.minimum(requested,0.),tag+"月末卖单金额",DOLLAR)
    wanted = np.maximum(requested,0.)
    scale = np.divide(np.maximum(actual,0.).sum(1),wanted.sum(1),
                      out=np.ones(len(ix)),where=wanted.sum(1)>1.e-7)
    require(scale.max() <= 1.+1.e-6, tag+"月末买入超出计划")
    same(wanted*scale[:,None], np.maximum(actual,0.),tag+"月末买单未同比例成交",DOLLAR)
    after = before + daily[NAMES].to_numpy()
    after[:, 6] -= fee
    require(after.min() >= -1.e-6, tag+"开盘交收后有负库存")
    require(not ((scale < 1.-1.e-6) & (after[ix,6] > DOLLAR)).any(), tag+"有资金时错误缩买")
    same(after*intra, closing, tag+"成交与收盘库存不符", DOLLAR)
    pnl = (before-prior) + after*(intra-1.)
    same(pnl, book[["pnl_"+s for s in NAMES]].to_numpy(), tag+"逐腿损益", DOLLAR)
    rebuilt = np.r_[CAPITAL, CAPITAL+np.cumsum(pnl.sum(axis=1)-fee)]
    same(rebuilt[1:], nav, tag+"净值重建", DOLLAR)
    return rebuilt, float(np.abs(rebuilt[1:]-nav).max())


def scenarios(root, nav, res, dates, rf, anchored, keys):
    daily = read(root/"returns.csv.gz")
    require(daily.date.tolist()==dates, "情景收益日期")
    fees = {"regular":10, "low":5, "high":20, "shares":10, "weight":10}
    ver = read(HERE/"versions.csv").set_index("key")
    require(len(res)==2*len(fees)*len(keys), "情景覆盖")
    require(not res.duplicated(["key","mode","window"]).any(),"重复的情景结果")
    for record in res.itertuples(index=False):
        k, mode = record.key, record.mode
        label = k+"_"+mode
        require(mode in fees and record.fee_bps==fees[mode] and record.version==ver.loc[k,"version"], label+"费率或版本")
        r = daily[label].to_numpy()
        i = {"full":0,"since2014":int(np.searchsorted(dates,"2014-01-01"))}[record.window]
        require((record.first,record.last,record.days)==(dates[i],dates[-1],len(dates)-i),label+"窗口边界")
        path = np.r_[1., (1.+r[i:]).cumprod()]
        years = ((date.fromisoformat(dates[-1])-date.fromisoformat(dates[i])).days+1)/365.2425
        calc = metrics(path, rf[i:], years)
        same(calc,np.array([getattr(record,h) for h in METRICS]),label+" "+record.window+"六指标")
        require(record.pass_both == bool(calc[0]>.10 and calc[1]<=.1524),label+"未按精确回撤门槛判断")
        if i==0:
            if k in ANCHORS:
                same(r,anchored[label].to_numpy(),label+"逐日收益锚点",1.e-10)
            if mode=="regular":
                same(CAPITAL*path[1:],nav[k].to_numpy(),label+"收益与净值",DOLLAR)


def overlay(root, nxt, signals, limits):
    events = read(root/"events.csv")
    require(not events.duplicated(["key","signal"]).any(), "月内同日重复信号")
    require(events.signal.map(nxt).tolist()==events.execution.tolist(), "增强增量成交日")
    ix = np.searchsorted(signals,events.signal.to_numpy(),side="right")-1
    require((ix>=0).all() and not events.signal.isin(signals).any(), "月内目标和月末冲突")
    same(events.limit.to_numpy(),limits[ix],"月内沿用的当月股票上限")
    require(events.intensity.between(0,1).all() and events.free.min()>=-TOL and
            events.room.min()>=-TOL and (events.room-events.free).max()<=TOL, "增量申请超过资金")
    same(events.room*events.intensity,events.requested.to_numpy(),"分档增量与实际申请不一致")
    active = events[events.requested>1.e-10]
    require((active.stock_rc-active.limit).max()<=TOL+1.e-12, "月内主动申请突破风险预算")
    return len(events)


def verify(out):
    for f, h in DIGESTS.items():
        require(sha256((HERE/f).read_bytes()).hexdigest()==h, "输入摘要变化 "+f)
    panel = read(HERE/"parent/engine/data/etf_prices.csv")
    anchored = read(HERE/"anchors_returns.csv")
    initial = read(HERE/"anchors_targets.csv")
    baseline = read(HERE/"anchors_results.csv")
    nav = read(out/"nav.csv")
    res = read(out/"results.csv")
    ledger = read(out/"ledger.csv.gz")
    orders = read(out/"orders.csv.gz")
    targets = read(out/"targets.csv")
    dates = nav.date.tolist()
    keys = nav.columns[1:].tolist()
    require(set(keys)==set(read(HERE/"versions.csv").key), "账户与事前登记不一致")
    require(len(keys)==len(set(keys)) and set(ANCHORS)<=set(keys), "组合清单或锚点")
    require(len(dates)==4654 and dates[0]=="2008-06-02" and dates[-1]=="2026-11-30"
            and dates==anchored.date.tolist(), "主窗不一致")
    require(panel.date.is_unique and panel.date.is_monotonic_increasing, "价格日期不唯一")
    start = panel.date.tolist().index(dates[0])
    require(start>=211 and panel.date.tolist()[start:]==dates, "预热或主窗缺失")
    all_dates = panel.date.tolist()
    signals = [t for t,u in zip(all_dates[start-1:], dates) if t[:7]!=u[:7]]
    require(len(signals)==222, "月末数错误")
    nxt = dict(zip(all_dates[start-1:], dates))
    require(orders.signal.map(nxt).tolist()==orders.execution.tolist(), "订单未在下一开盘成交")
    full = res[(res["mode"]=="regular") & (res["window"]=="full")].set_index("key")
    require(full.index.is_unique, "主结果重复")
    for group in (ledger, orders, targets, res):
        require(set(group.key)==set(keys) and not group.key.isna().any(), "账户集合不一致")
    require(set(full.index)==set(keys), "主窗口结果不完整")
    op = panel[["open_"+s for s in NAMES]].to_numpy()
    close = panel[["close_"+s for s in NAMES]].to_numpy()
    over = op[start:]/close[start-1:-1]
    intra = close[start:]/op[start:]
    r = close[1:]/close[:-1]-1.
    rf = r[start-1:, 6]
    years = ((date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days+1)/365.2425
    ix = np.array([all_dates.index(t) for t in signals])
    sample = np.stack([np.cov(r[t-210:t].T, ddof=1) for t in ix])
    cov = .75*sample + .25*np.eye(7)*sample
    fast = pd.Series(close[:, 4]).rolling(20).mean()
    slow = pd.Series(close[:, 4]).rolling(120).mean()
    under = pd.Series(np.sign(fast-slow)).replace(0, np.nan).ffill().fillna(1.).to_numpy()<0
    haircut = np.where(under[ix], .5, 1.)
    limits = initial[initial.key=="ROOM"].limit.to_numpy()
    for k in ANCHORS:
        chk = baseline[(baseline.key==k)&(baseline.window=="全期")].set_index("mode")
        actual = res[(res.key==k)&(res.window=="full")].set_index("mode")
        require(actual.index.is_unique, "场景重复 "+k)
        for mode in chk.index:
            require(mode in actual.index, "缺少锚点情景 "+k+" "+mode)
            same(actual.loc[mode, METRICS].to_numpy(dtype=float),
                 chk.loc[mode, METRICS].to_numpy(dtype=float), k+" "+mode+"指标变化")
    scenarios(out,nav,res,dates,rf,anchored,keys)
    decisions = overlay(out,nxt,signals,limits)
    errors = []
    for key in keys:
        b = ledger[ledger.key==key]
        tx = orders[orders.key==key]
        z = targets[targets.key==key]
        rc_difference = verify_targets(key,z,tx[tx.kind=="month"],signals,cov,initial,limits,haircut)
        path, gap = account(key,b,tx,nav[key].to_numpy(),over,intra,dates,z)
        same(metrics(path,rf,years), full.loc[key,METRICS].to_numpy(dtype=float), key+"净风险指标")
        if key in ANCHORS:
            same(path[1:]/path[:-1]-1,anchored[key+"_regular"].to_numpy(),key+"逐日锚点",1.e-10)
        errors.append((gap,rc_difference))
    print(f"PASS  {len(keys)} accounts | {len(targets)} month-end targets | {len(orders)} orders | {len(ledger)} account days")
    print(f"{decisions} intra-month signals | {len(res)} scenario windows | 2 x 5 anchor paths")
    print("Max NAV gap USD %.3g | max positive Euler overshoot %.3g" %
          (max(a for a,b in errors),max(0.,max(b for a,b in errors))))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="独立验证主成本净值、成交、持仓、预算与双锚数据")
    cli.add_argument("--out", type=Path, default=HERE/"evidence")
    verify(cli.parse_args().out)
