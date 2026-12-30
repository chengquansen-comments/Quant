"""五行诊断。只读冻结交易回放，不产生信号、订单或合成仓位。"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ASSETS = 'SPY TLT IEF GLD DBC QQQ BIL'.split()
PHASES = ('修复', '扩张', '转弱', '收缩')
SCALES = ((21, 63), (5, 21), (42, 126))
COSTS = ('regular', 'high')
ANCHOR = 'WALK'


def frame(file, **kwargs):
    return pd.read_csv(file, float_precision='round_trip', keep_default_na=False, **kwargs)


def same(a, b, tol=1.e-10):
    np.testing.assert_allclose(a, b, rtol=0, atol=tol)


def part(x, y):
    return float(x / y) if y else np.nan


def mean(x):
    return float(x.mean()) if len(x) else np.nan


def es95(x):
    return -np.sort(x)[:int(np.ceil(.05 * len(x)))].mean() if len(x) else np.nan


def runs(mask):
    return np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0])).reshape(-1, 2)


def markets(close, start, n):
    """先计算共同的外部市场状态和事件，任何策略都不能改变观察日期。"""
    spy, qqq = close[:, 0], close[:, 5]
    for key, y in [('mix', np.sqrt(spy * qqq)), ('SPY', spy), ('QQQ', qqq)]:
        prices = pd.Series(y)
        for f, s in SCALES:
            up = prices.to_numpy() > prices.rolling(f).mean().to_numpy()
            aligned = (prices.rolling(f).mean() > prices.rolling(s).mean()).to_numpy()
            ph = np.where(up, np.where(aligned, 1, 0), np.where(aligned, 2, 3))
            state = ph[start:start + n]
            change = (state == 0) & (~up[start-1:start+n-1])
            ids, first = [], 0
            for t in np.flatnonzero(change):
                if t >= first and t + 21 <= n:
                    ids.append(t)
                    first = t + 21
            ids = np.asarray(ids, dtype=int)
            returns = y[start + ids + 21] / y[start + ids] - 1.
            yield key, f, s, state, ids, returns


def wood(nav, ids, succeeded, gap):
    window = nav[ids[:, None] + np.arange(22)] / nav[ids, None] - 1.
    early, end = window[:, 5], window[:, -1]
    low, giveback = window[:, :6].min(1), window.max(1) - end
    after = ((1 + early) / (1 + gap[ids]) - 1.) if gap is not None else np.full(len(ids), np.nan)
    stats = dict(wood_n=len(ids), wood_success_n=int(succeeded.sum()),
                 wood5=mean(early[succeeded]), wood21=mean(end[succeeded]),
                 false5=mean(early[~succeeded]), false21=mean(end[~succeeded]),
                 wood_hit=mean(early[succeeded] > 0), low5=mean(low),
                 giveback21=mean(giveback[succeeded]), open5=mean(after[succeeded]))
    return stats, early, end, low, giveback, after


def underwater(nav, dates, key, mode, rows):
    cal = pd.Series(nav, index=pd.to_datetime(dates)).resample('D').ffill()
    dd = (1. - cal / cal.cummax()).to_numpy()
    spells = runs(dd > 1.e-11)
    levels = []
    for left, right in spells:
        low = left + np.argmax(dd[left:right])
        recovered = right < len(dd)
        depth = dd[low]
        peak = left - 1
        last = min(right, len(dd) - 1)
        levels.append(depth)
        rows.append(dict(key=key, mode=mode, prior_high=cal.index[peak].date(),
                         trough=cal.index[low].date(), depth=depth,
                         recovery=cal.index[right].date() if recovered else '',
                         right_censored=int(not recovered), underwater_days=right-left,
                         peak_to_end_days=last-peak, trough_to_end_days=last-low))
    levels = np.asarray(levels)
    return dict(ulcer=np.sqrt(np.mean(dd**2)), underwater_fraction=(dd > 1.e-11).mean(),
                longest=int((spells[:, 1] - spells[:, 0]).max()) if len(spells) else 0,
                over10=int((levels > .10).sum()), over15=int((levels > .15).sum()),
                over20=int((levels > .20).sum()), days_over10=int((dd > .10).sum()))


def review(out, root=HERE):
    px = frame(root/'parent/engine/data/etf_prices.csv')
    ret = frame(out/'returns.csv.gz')
    info = frame(out/'results.csv')
    info = info.loc[info.window == 'full'].set_index(['key', 'mode'])
    assert info.index.is_unique
    keys = info.index.get_level_values(0).unique().tolist()
    assert ANCHOR in keys
    holdings = frame(out/'ledger.csv.gz', usecols=['date', 'key', 'nav', 'turnover', 'fee', *ASSETS])
    assert set(holdings.key) == set(keys)
    books = {k: v for k, v in holdings.groupby('key', sort=False)}
    days = ret.date.to_numpy()
    n = len(days)
    start = px.date.tolist().index(days[0]) - 1
    assert start > max(s for _, s in SCALES)
    dates = px.date.to_numpy()[start:start + n + 1]
    assert np.array_equal(dates[1:], days)
    close = px[['close_' + a for a in ASSETS]].to_numpy()
    opening = px[['open_' + a for a in ASSETS]].to_numpy()
    overnight = opening[start+1:start+n+1] / close[start:start+n] - 1.
    markets0 = list(markets(close, start, n))
    annual = ((pd.Timestamp(days[-1]) - pd.Timestamp(days[0])).days + 1) / 365.2425
    summaries, regimes, repairs, robustness, spells = [], [], [], [], []
    for k in keys:
        q = books[k]
        assert np.array_equal(q.date.to_numpy(), days)
        held_before = np.vstack([np.eye(7)[6], q[ASSETS].to_numpy()[:-1]])
        prior_gap = (held_before * overnight).sum(1)
        for mode in COSTS:
            r = ret[k + '_' + mode].to_numpy()
            ref = ret[ANCHOR + '_' + mode].to_numpy()
            h = info.loc[k, mode]
            if mode == 'regular':
                gap = prior_gap
                same(q.BIL.mean(), h.BIL)
                same(q.fee.sum(), h.fee, 1.e-6)
                same(q.turnover.sum()/annual, h.turnover)
                same(q.nav.to_numpy(), 1.e5 * np.cumprod(1. + r), 1.e-5)
            else:
                gap = None
            nav = np.r_[1., np.cumprod(1.+r)]
            log_gain = np.log1p(r)
            log_delta = log_gain - np.log1p(ref)
            loss = es95(r)
            depth = 1. - nav / np.maximum.accumulate(nav)
            same([nav[-1]**(1./annual)-1., depth.max(), loss], [h.cagr, h.max_drawdown, h.daily_es95])
            soil = underwater(nav, dates, k, mode, spells)
            blocks = log_gain[:n // 63 * 63].reshape(-1, 63).sum(1)
            base = dict(key=k, version=h.version, mode=mode, bps=int(h.bps))
            for market, f, s, ph, ids, move in markets0:
                success = move > 0.
                stats, early, end, low, giveback, after = wood(nav, ids, success, gap)
                robustness.append(dict(**base, market=market, fast=f, slow=s, **stats))
                if market != 'mix':
                    continue
                for j, period in enumerate(PHASES):
                    mask = ph == j
                    regimes.append(dict(**base, fast=f, slow=s, phase=period, days=int(mask.sum()),
                                        runs=len(runs(mask)), log_gain=log_gain[mask].sum(),
                                        log_vs_walk=log_delta[mask].sum(), avg_day=mean(r[mask]),
                                        es=es95(r[mask]), prior_BIL=mean(held_before[mask,6]) if gap is not None else np.nan))
                same(sum(z['log_vs_walk'] for z in regimes[-4:]), log_delta.sum())
                if f != 21:
                    continue
                for i, t in enumerate(ids):
                    repairs.append(dict(**base, signal=dates[t], next_open=dates[t+1],
                                        end5=dates[t+5], end21=dates[t+21], index21=move[i],
                                        success=int(success[i]), r5=early[i], r21=end[i],
                                        low5=low[i], giveback21=giveback[i],
                                        overnight=gap[t] if gap is not None else np.nan, open5=after[i]))
                higher, lower = ref > 0., ref < 0.
                summary = dict(**base, **stats, cagr=h.cagr, terminal=nav[-1]*1.e5,
                               up=part(r[higher].sum(), ref[higher].sum()),
                               down=part(r[lower].sum(), ref[lower].sum()),
                               upside_days=int(higher.sum()), downside_days=int(lower.sum()),
                               **soil, blocks63=len(blocks), negative63=int((blocks < 0).sum()),
                               std63=blocks.std(ddof=1), max_drawdown=depth.max(), es=loss,
                               worst_day=-r.min(), BIL=h.BIL, turnover=h.turnover, fee=h.fee,
                               shares_delta=info.loc[(k,'shares'),'cagr'] - h.cagr if gap is not None else np.nan,
                               weight_delta=info.loc[(k,'weight'),'cagr'] - h.cagr if gap is not None else np.nan,
                               sortino=h.sortino, calmar=h.calmar, sharpe=h.sharpe)
                summaries.append(summary)
    summary = pd.DataFrame(summaries)
    assert len(summary) == len(keys) * 2
    for col in ('wood5', 'wood21', 'false5', 'low5', 'cagr', 'ulcer', 'longest', 'over10',
                'max_drawdown', 'es', 'BIL', 'turnover', 'fee', 'sharpe', 'sortino', 'calmar'):
        match = summary.loc[summary.key == ANCHOR].set_index('mode')[col]
        summary['delta_' + col] = summary[col] - summary['mode'].map(match)
    for name, rows in [('five', summary), ('five_repairs', repairs),
                       ('five_sensitivity', robustness), ('five_cycles', regimes), ('five_spells', spells)]:
        pd.DataFrame(rows).to_csv(out/(name+'.csv'), index=False, encoding='utf-8-sig')
    source = summary.loc[(summary.key == ANCHOR) & (summary['mode'] == 'regular')].iloc[0]
    print('PASS', len(summary), 'five-element rows,', len(repairs), 'repair records,',
          len(regimes), 'cycle rows,', int(source.wood_n), 'common repairs,', int(source.wood_success_n), 'successes')


if __name__ == '__main__':
    cmd = argparse.ArgumentParser()
    cmd.add_argument('--out', type=Path, default=HERE/'evidence')
    review(cmd.parse_args().out)
