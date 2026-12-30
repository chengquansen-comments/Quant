"""离线交收审计。只读价格、计划和净成交表，不调用回测器或策略。"""
from datetime import date
from hashlib import sha256
from pathlib import Path
import json
import argparse
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SY = "SPY TLT IEF GLD DBC QQQ BIL".split()
MODES = {"regular": 10, "low": 5, "high": 20, "shares": 10, "weight": 10}
USD = 1.e-5
TOL = 2.e-9
MONEY = 100000.
HASHES = {
    "parent/engine/data/etf_prices.csv": "1b8dcc92a3f2b816fe107ec9c3615974abc0649ea0598a57b30281f836570a7c",
    "ref_returns.csv": "8db105f5f82ed782d4db61519ce46b0b0b26d1a224911e156727af75227f8e12",
    "ref_targets.csv": "bb506c5237192ae25135a102e0ae4b5797c0fa58d4721eafc249a5eb785607cd",
    "anchors.csv": "b79faac30c0df6b1d6b4580d46ca7c660d45e34685ee3525552c930213052acf",
}


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def same(x, y, msg, atol=TOL):
    np.testing.assert_allclose(x, y, rtol=0., atol=atol, equal_nan=False, err_msg=msg)


def read(p):
    return pd.read_csv(p, encoding="utf-8-sig", float_precision="round_trip")


def load_inputs():
    for f, h in HASHES.items():
        check(sha256((ROOT/f).read_bytes()).hexdigest() == h, "输入摘要变化 " + f)
    prices = read(ROOT/"parent/engine/data/etf_prices.csv")
    dates = prices.date.to_numpy()
    check((dates[1:] > dates[:-1]).all(), "日期乱序或重复")
    start = prices.date.to_list().index("2008-06-02")
    op = prices[["open_"+x for x in SY]].to_numpy()
    cl = prices[["close_"+x for x in SY]].to_numpy()
    check(np.isfinite(op).all() and np.isfinite(cl).all()
          and min(op.min(), cl.min()) > 0., "价格异常")
    check(dates[-1] == "2026-11-30" and len(dates)-start == 4654, "评价日期变化")
    months = np.flatnonzero(dates[:-1].astype("U7") != dates[1:].astype("U7"))
    months = months[months >= start - 1]
    check(len(months) == 222 and months[0] == start - 1, "月末时点变化")
    # 时点 t 的最后一个收益为 close[t] / close[t-1] − 1。
    ret = cl[1:] / cl[:-1] - 1.
    sample = np.stack([np.cov(ret[t-210:t].T) for t in months])
    cov = .75*sample + .25*sample*np.eye(7)
    avg = prices.close_DBC
    status = (avg.rolling(20).mean() - avg.rolling(120).mean()).replace(0., np.nan)
    guard = status.ffill().lt(0.).to_numpy()
    return dates, start, op, cl, months, cov, guard


def metrics(net, days, rf, fee, turnover, weights):
    nav = np.r_[1., np.cumprod(1.+net)]
    high = np.maximum.accumulate(nav)
    dd = 1. - nav/high
    t = int(np.argmax(dd))
    p = int(np.argmax(nav[:t+1]))
    hit = np.flatnonzero(nav[t:] >= nav[p])
    years = ((date.fromisoformat(str(days[-1])) - date.fromisoformat(str(days[0]))).days + 1) / 365.2425
    excess = net - rf
    avg = np.mean(excess)*np.sqrt(252.)
    annual = np.expm1(np.log(nav[-1])/years)
    n = len(net)
    tail = -np.sort(net)[:int(np.ceil(.05*n))].mean()
    values = dict(days=n, return_total=nav[-1]-1, cagr=annual, max_drawdown=dd[t],
                  daily_es95=tail, volatility=net.std(ddof=1)*np.sqrt(252.),
                  sharpe=avg/excess.std(ddof=1),
                  sortino=avg/np.sqrt(np.mean(np.square(np.minimum(excess, 0.)))),
                  calmar=annual/dd[t], turnover=turnover.sum()/years, fee=fee.sum(),
                  stock=weights[:, [0, 5]].sum(1).mean(), **dict(zip(SY, weights.mean(0))))
    labels = dict(first=days[0], last=days[-1], peak_date=days[p-1] if p else "期初",
                  trough_date=days[t-1], recovered_date=days[t+hit[0]-1] if len(hit) else "未恢复")
    return values, labels


ANCHORS = ("WALK", "L02c", "L01", "L03d")
REQ = ["req_" + v for v in SY[:6]]


def inspect_targets(tg, ids, dates, start, cl, months):
    """信号发生时最近已完成月度上限与滚动协方差，覆盖月中所有新增整组目标。"""
    ref = read(ROOT/"ref_targets.csv")
    control = read(ROOT/"anchors.csv").query('key == "ROOM"')
    check(control.signal.tolist() == dates[months].tolist(), "原月末上限与价格日历不符")
    cap = control["limit"].to_numpy()
    ix = pd.Index(dates).get_indexer(tg.signal)
    check((ix >= start - 1).all() and (ix < len(dates) - 1).all(), "计划信号日越界")
    check(not tg.duplicated(["key", "signal"]).any(), "同日有重复整组目标")
    check(np.array_equal(dates[ix+1], tg.execution.to_numpy()), "计划执行日并非下一开盘")
    check(np.array_equal(tg.monthly.to_numpy(), np.isin(ix, months).astype(int)), "月末标记错位")
    by_month = np.searchsorted(months, ix, side="right") - 1
    same(tg["limit"].to_numpy(), cap[by_month], "股票风险上限不符")
    w = tg[SY].to_numpy()
    check(np.isfinite(w).all() and w.min() >= -TOL, "目标负仓或无效数值")
    same(w.sum(1), 1., "目标资金不守恒")
    check((w[:, 0]+w[:, 5]).max() <= .65+TOL, "股票合计目标超限")
    check((w[:, 1]+w[:, 2]).max() <= .65+TOL, "国债合计目标超限")
    check(w[:, 3:5].max() <= .30+TOL, "商品或黄金目标超限")
    days, loc = np.unique(ix, return_inverse=True)
    r = cl[1:]/cl[:-1] - 1.
    sample = np.stack([np.cov(r[t-210:t].T, ddof=1) for t in days])
    cov = (.75*sample + .25*sample*np.eye(7))[loc]
    rc = w*np.einsum("ijk,ik->ij", cov, w)
    same(tg.vol.to_numpy(), np.sqrt(rc.sum(axis=1)*252.), "计划波动率")
    denom = rc[:, :6].sum(axis=1)
    cash_only = w[:, :6].sum(1) < 1.e-12
    check(np.all((denom > 0.) | cash_only), "风险分母非正")
    share = np.divide(rc[:, 0]+rc[:, 5], denom, out=np.zeros(len(ix)), where=~cash_only)
    same(tg.stock_rc.to_numpy(), share, "股票风险贡献占比")
    over = float((share-cap[by_month]).max())
    check(over <= TOL, "股票风险贡献超限")
    if "rc_SPY" in tg:
        same(tg[["rc_"+s for s in SY]].to_numpy(), rc/rc.sum(axis=1)[:, None], "资产风险贡献")
    if "raw_DBC" in tg:
        raw = tg.raw_DBC.to_numpy()
        check((raw >= -TOL).all() and (raw <= .30 + TOL).all(), "保护前商品资金超限")
    for k, panel in tg.groupby("key", sort=False):
        check(panel.signal.is_monotonic_increasing, str(k)+" 目标日历乱序")
        m = panel[panel.monthly == 1]
        check(m.signal.tolist() == dates[months].tolist(), str(k)+" 月末目标缺失")
        if k in ANCHORS:
            check(len(panel) == len(months), str(k)+" 锚点新增整组订单")
            cols = SY+["stock_rc", "limit"]
            if "raw_DBC" in m:
                cols += ["raw_DBC"]
            same(m[cols].to_numpy(), ref.loc[ref.key == k, cols].to_numpy(), str(k)+" 锚点目标")
    return over


def inspect_path(key, mode, orders, tg, dates, start, op, cl, guard, regular_nav):
    """直接从净成交和七资产份额重建资产负债表，另从目标与费用预算核对可成交金额。"""
    tag = key+" "+mode+" "
    fee_rate = MODES[mode]/10000.
    delay = 2 if mode in ("shares", "weight") else 1
    days = dates[start:]
    n = len(days)
    si = pd.Index(dates).get_indexer(orders.signal)
    check(np.all((si >= start-1) & (si + delay < len(dates))), tag+" 订单日期越界")
    check(orders.signal.is_unique and orders.signal.is_monotonic_increasing, tag+" 重复或乱序成交")
    check(np.array_equal(orders.execution, dates[si+delay]), tag+" 执行时钟不符")
    check(set(orders.kind) <= {"month", "guard", "event"}, tag+" 未知成交类型")
    check(np.array_equal(orders.monthly.to_numpy(), (orders.kind=="month").to_numpy()), tag+" 月末标记")
    whole = (orders.kind!="guard").to_numpy()
    expected = tg[tg.signal < dates[-delay]]
    check(orders.signal.to_numpy()[whole].tolist() == expected.signal.tolist(), tag+" 整组信号缺漏")
    check(np.array_equal(orders.monthly.to_numpy()[whole], expected.monthly.to_numpy()), tag+" 订单合并")
    check((guard[si[~whole]] != guard[si[~whole]-1]).all(), tag+" 非翻转日商品单")
    check(np.isfinite(orders[SY+REQ+["fee","turnover_usd"]].to_numpy()).all(), tag+" 无效数值")
    ix = si+delay-start
    flow = np.zeros((n, 7))
    flow[ix] = orders[SY].to_numpy()
    same(flow.sum(1), 0., tag+" 各腿交易金额未抵消", USD)
    same(flow[ix[~whole]][:, [0,1,2,3,5]], 0., tag+" 商品单调整非商品资产", USD)
    gross = np.abs(flow).sum(axis=1)
    fee = gross*fee_rate
    same(orders.turnover_usd.to_numpy(), gross[ix], tag+" 交易额", USD)
    same(orders.fee.to_numpy(), fee[ix], tag+" 手续费", USD)
    delta = flow.copy()
    delta[:, -1] -= fee
    units = np.cumsum(delta / op[start:], axis=0)
    initial = np.eye(7)[-1]*MONEY/cl[start-1]
    units += initial
    inventory = np.vstack([initial, units[:-1]])
    opened = inventory * op[start:]
    after = units * op[start:]
    check(after.min() >= -USD, tag+" 交收后负仓或借款")
    same(after-opened, delta, tag+" 交收偏差", USD)
    mark = units * cl[start:]
    totals = mark.sum(1)
    check(np.isfinite(mark).all() and np.min(totals)>0., tag+" 收盘资产无效")
    prior = np.r_[MONEY, totals[:-1]]
    overnight = inventory*(op[start:] - cl[start-1:-1])
    intraday = units*(cl[start:] - op[start:])
    legs = overnight+intraday
    same(legs.sum(1)-fee, totals-prior, tag+" 隔夜与日内损益", USD)
    path = MONEY+np.cumsum(legs.sum(1)-fee)
    same(path, totals, tag+" 归因加总", USD)
    # 月末和日中整组信号使用对应模式的信号收盘库存及目标。
    req = orders[REQ].to_numpy()
    check(req.min()>=-TOL, tag+" 卖单超过持仓")
    resolution = si[whole] + int(mode=="weight")
    snap = np.r_[MONEY, regular_nav if mode=="shares" else totals][resolution-start+1]
    desired_value = snap[:, None]*expected[SY[:6]].to_numpy()
    same(req[whole]*cl[resolution,:6], desired_value, tag+" 请求与冻结目标不符", USD)
    before = opened[ix]
    requested = req*op[si+delay, :6] - before[:, :6]
    sell = (-requested).clip(min=0.).sum(1)
    gross_buy = requested.clip(min=0.)
    buy = gross_buy.sum(1)
    # 成本为两倍单边费率乘买卖额较大者。双不等式按可用短债与卖出额共同约束。
    available = before[:, 6]+sell
    paid = 2*fee_rate
    cap = np.minimum(available/(1.+paid), available-sell*paid).clip(min=0.)
    fraction = np.divide(cap, buy, out=np.ones(len(ix)), where=buy>0.).clip(max=1.)
    expected_fill = requested.clip(max=0.) + gross_buy*fraction[:,None]
    same(flow[ix,:6], expected_fill, tag+" 股数与真实可买金额不符", USD)
    weights = mark/totals[:,None]
    return dict(nav=totals, net=totals/prior-1., pnl=legs, fee=fee,
                turnover=gross/prior, weights=weights,
                reprice=float(np.max(np.abs(flow[ix,:6]-expected_fill))),
                drift=int(((weights[:,0]+weights[:,5])>.65+1.e-10).sum()),
                peak_equity=float((weights[:,0]+weights[:,5]).max()))


def verify(out):
    dates, start, op, cl, months, cov, guard = load_inputs()
    days = dates[start:]
    rf = cl[start:,6]/cl[start-1:-1,6]-1.
    benchmark = cl[start:,0]/cl[start-1:-1,0]-1.
    ids = read(ROOT/"versions.csv").key.to_list()
    check(len(ids) == len(set(ids)) and set(ANCHORS)<=set(ids), "登记缺失或编号重复")
    anchors = read(ROOT/"ref_returns.csv")
    original = read(ROOT/"ref_results.csv")
    targets = read(out/"targets.csv")
    orders = read(out/"orders.csv.gz")
    book = read(out/"ledger.csv.gz")
    nav = read(out/"nav.csv")
    series = read(out/"returns.csv.gz")
    results = read(out/"results.csv")
    for table in (targets, orders, book, results):
        check(set(ids)==set(table.key), "账户与版本未对齐")
    for table in (nav, series, anchors):
        check(np.array_equal(days, table.date), "日历不一致")
    check(set(nav) == set(ids)|{"date"}, "净值列与登记数量不符")
    check(set(series) == {k+"_"+m for k in ids for m in MODES}|{"date"}, "收益序列数量不符")
    check(set(orders["mode"]) == set(MODES), "成交场景不齐")
    check(set(results["mode"]) == set(MODES), "指标场景不齐")
    check({"cagr","max_drawdown","volatility","sharpe","sortino","calmar","daily_es95"} <= set(results),
          "绩效指标缺失")
    max_rc = inspect_targets(targets, ids, dates, start, cl, months)
    ledger = {k:g for k,g in book.groupby("key",sort=False)}
    plans = {k:g for k,g in targets.groupby("key",sort=False)}
    trade = {tag:g for tag,g in orders.groupby(["key","mode"],sort=False)}
    windows = {"full":np.ones(len(days),bool), "since2014":days>="2014"}
    indexed = results.set_index(["key","mode","window"])
    original = original.set_index(["key","mode","window"])
    check(indexed.index.is_unique and len(indexed)==len(ids)*len(windows)*len(MODES), "情景窗口数量")
    max_diff = max_nav = max_amt = max_drift = max_stock = 0.
    drift_regular = 0
    expected = 0
    for key in ids:
        regular = None
        for mode,bps in MODES.items():
            tag = key+" "+mode+" "
            path = inspect_path(key, mode, trade[key,mode], plans[key], dates, start, op, cl, guard, regular)
            net = path["net"]
            col = key+"_"+mode
            saved = series[col].to_numpy()
            same(net,saved,tag+"日收益重建",1.e-10)
            max_diff = max(max_diff,float(np.abs(net-saved).max()))
            max_amt = max(max_amt,path["reprice"])
            max_drift = max(max_drift,path["drift"])
            max_stock = max(max_stock,path["peak_equity"])
            if key in ANCHORS:
                same(net,anchors[col].to_numpy(),tag+"基准日收益不符",1.e-10)
            if mode=="regular":
                regular = path["nav"]
                frame = ledger[key]
                check(np.array_equal(frame.date,days), tag+"持仓日期不一致")
                same(regular,nav[key].to_numpy(),tag+"独立核算净值",USD)
                same(regular,frame.nav.to_numpy(),tag+"日账净值",USD)
                max_nav = max(max_nav,float(np.max(abs(regular-frame.nav.to_numpy()))),
                              float(np.max(abs(regular-nav[key].to_numpy()))))
                same(path["fee"],frame.fee.to_numpy(),tag+"逐日费用",USD)
                same(path["turnover"],frame.turnover.to_numpy(),tag+"日换手率")
                same(path["weights"],frame[SY].to_numpy(),tag+"逐日实际权重")
                same(path["pnl"],frame[["pnl_"+s for s in SY]].to_numpy(),tag+"七腿损益",USD)
                drift_regular += path["drift"]
            for period,m in windows.items():
                expected += 1
                row = indexed.loc[(key,mode,period)]
                values, labels = metrics(net[m],days[m],rf[m],path["fee"][m],path["turnover"][m],path["weights"][m])
                values["beta"] = np.cov(net[m], benchmark[m])[0,1]/benchmark[m].var(ddof=1)
                values["bps"] = bps
                for field in set(values) & set(row.index):
                    same(row[field],values[field],tag+period+" "+field,USD if field=="fee" else 1.e-8)
                for field in set(labels) & set(row.index):
                    check(row[field]==labels[field],tag+period+" "+field)
                if "target" in row:
                    ok = values["cagr"]>=.15 and values["max_drawdown"]<=.10
                    check(bool(row["target"])==ok,tag+period+" 双门槛")
                if key in ANCHORS:
                    base = original.loc[(key,mode,period)]
                    for field in ["cagr","volatility","max_drawdown","daily_es95","sharpe","calmar","sortino"]:
                        same(values[field],base[field],tag+period+" 归档基准 "+field)
    return dict(accounts=len(ids),anchor_paths=len(ANCHORS)*len(MODES),
                return_paths=len(ids)*len(MODES),windows=expected,targets=len(targets),
                orders=len(orders),account_days=len(book),max_daily_return_error=max_diff,
                max_nav_error_usd=max_nav,max_abs_leg_order_error_usd=max_amt,
                max_euler_excess=max_rc,max_stock_weight=max_stock,max_stock_drift_sessions=max_drift,
                total_stock_drift_days_regular=drift_regular)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description="独立复算所有账户的成交、持仓与绩效")
    parser.add_argument("--out",type=Path,default=ROOT/"evidence")
    print("PASS",json.dumps(verify(parser.parse_args().out),ensure_ascii=False))

