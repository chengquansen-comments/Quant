"""Replay Z2's short reserves using frozen daily opening and closing valuations."""

from itertools import product
from math import isclose
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_reserve_tier_distribution as tier
from .backtest_catalog import catalog_lock, read_json

ID, VERSION = 'z2-daily-defense-replay', '0.1.0'
ROUTE, Z1, PH, BASE, CLOCK = tier.route, tier.Z1, tier.PH, tier.BASE, tier.CLOCK
RUN = tier.RUN.parent / f'{ID}_20261205'
RESEARCH = ROUTE.asym.opening.parent
BREADTH = RESEARCH.release.breadth
LAYERS = (RESEARCH.release.CONTROL, RESEARCH.BREADTH)
CLOCKS, RESERVES = ('neither','large_cut'), (1.25,1.5,1.75)
CASES = {f'z2-daily-defense-{i:02d}@{VERSION}': dict(layer=p, v7_clock=t, v7_scale=s)
         for i,(p,t,s) in enumerate(product(LAYERS,CLOCKS,RESERVES),1)}
DAILY_FIELDS = ('base_crypto','crypto','v7','v7_open','v7_existing')


def schedules(days, clocks, marks, fee, raw, spec):
    next_day = {d:n for d,n in zip(days,days[1:])}
    crypto = {clocks[next_day[d]][1]: t for d,t in CLOCK.changed(raw[0],days) if d in next_day}
    _, fills = ROUTE.asym.path(days,clocks,marks,raw[1],fee,spec['v7_scale'],spec['v7_clock'])
    return crypto, {f['timestamp']:f['target'] for f in fills}


def daily_delay(days, clocks, times):
    next_day = {d:n for d,n in zip(days,days[1:])}
    opens = {t[0]:d for d,t in clocks.items()}
    closes = {t[1]:d for d,t in clocks.items()}
    crypto = {clocks[next_day[closes[t]]][1]: w for t,w in times[0].items() if closes[t] in next_day}
    v7 = {}
    for t,w in sorted(times[1].items()):
        if t in opens:
            v7[clocks[opens[t]][1]] = w
        elif closes[t] in next_day:
            v7[clocks[next_day[closes[t]]][0]] = w
    return crypto,v7


def evaluate(days, clocks, marks, cost, times, base):
    fee = Z1.FEES[cost]
    closes = {t[1]:d for d,t in clocks.items()}
    opens = {t[0]:d for d,t in clocks.items()}
    assert times[0].keys() <= closes.keys() and times[1].keys() <= closes.keys()|opens.keys()
    crypto_quotes = {t:marks['crypto'][d] for t,d in closes.items()}
    v7_quotes = {t:marks['v7'][d] for t,d in closes.items()}
    v7_quotes.update({t:marks['v7_open'][opens[t]] for t in times[1] if t in opens})
    crypto,cf = CLOCK.overlay(crypto_quotes,times[0],closes,fee)
    semi,vf = CLOCK.overlay(v7_quotes,times[1],closes,fee)
    m,rows,transfers = CLOCK.prior.CASH.evaluate(days,crypto,semi,fee)
    return tier.point(m,base,cost),rows,dict(crypto=cf,v7=vf,outer=transfers)


def report(results, admitted):
    lines = ['# Z2 日线估值防守回放','',
             '加密采用下一共同收盘。V7 用冻结日开盘和日收盘估值；较早分支只提早幅度较大的减仓。'
             '敏感性改用下一可用日线估值，实际间隔随资产和交易日历而异。','',
             '| 版本 | 成本 | 常规 | 下一日线估值 | 最大贡献段撤销 |',
             '|---|---|---|---|---|']
    for n,costs in results.items():
        for c,r in costs.items():
            columns = [tier.mark_label(r[k]) if k in r else '前置门槛未通过' for k in ('regular','late','worst')]
            lines.append(f"| {n} | {c} | " + ' | '.join(columns) + ' |')
    lines += ['',f'各格依次为期末对基准、深回撤次数／收盘数和通过项。三场景双成本均通过 {len(admitted)} 个。已见历史。','']
    atomic_write(RUN/'report.md','\n'.join(lines).encode())


def run():
    hashes = ROUTE.source_files((BREADTH.RUN,ROUTE.asym.RUN))
    record,days,clocks,source,checked = RESEARCH.P.anchors_from_sources()
    hashes.update(checked)
    hashes[Path(__file__)] = Z1.digest(Path(__file__))
    ledger = read_json(BREADTH.RUN/'ledger.json')['schedule']
    official = read_json(ROUTE.asym.RUN/'results.json')['metrics']
    marks = {c:{k:a[k] for k in DAILY_FIELDS} for c,a in source.items()}
    protocol = dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,
                    capital=record['seed'],windows=(PH.OUTER_START,PH.OUTER_END),
                    costs=dict(outer=Z1.FEES,fee=record['fee'],slip=record['slippage']),
                    parameters=dict(limits=tier.GOAL.LIMITS,cutover=CLOCK.SEAM),
                    execution='由封存共同收盘信号判断。加密在下一共同收盘结算。V7 各分支在下一常规开盘或收盘结算。'
                              '延迟检查取后一可用的日线估值。两段按原连续账本和再平衡口径连接。',
                    scoring='双成本原四项、后一日线估值、最大贡献段及相邻参数。',
                    data_visibility=dict(evidence_class='已见历史，执行只用日线估值',
                                         sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'daily_inputs.json',dict(marks=marks,clocks=clocks))
        protocol['data_visibility']['daily_inputs_sha256'] = Z1.digest(RUN/'daily_inputs.json')
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(len(CASES),'个日线版本已冻结',flush=True)
        results, books, history, passed = {}, {}, [], []
        for c,a in marks.items():
            m,_,_ = CLOCK.prior.CASH.evaluate(days,a['base_crypto'],a['v7'],Z1.FEES[c])
            ref = official[c][BASE]
            assert isclose(m['whole']['ending'],ref['whole']['ending'],rel_tol=1e-12)
            assert (m['episodes'],m['deep_closes']) == (ref['episodes'],ref['deep_closes'])
        for n,spec in CASES.items():
            results[n],books[n],raw = {},{},{}
            for c,a in marks.items():
                base = official[c][BASE]
                normal = schedules(days,clocks,a,Z1.FEES[c],ledger[c][spec['layer']],spec)
                r,rows,trade = evaluate(days,clocks,a,c,normal,base)
                t,delayed,transactions = evaluate(days,clocks,a,c,daily_delay(days,clocks,normal),base)
                results[n][c] = dict(regular=r,late=t)
                books[n][c] = dict(regular=rows,late=delayed,normal_orders=trade,delayed_orders=transactions)
                raw[c] = normal
            if not tier.passes({c:r['regular']['gates'] for c,r in results[n].items()}):
                continue
            history.append(n)
            if not tier.passes({c:r['late']['gates'] for c,r in results[n].items()}):
                continue
            for c,a in marks.items():
                normal = raw[c]
                base = official[c][BASE]
                outcomes,worst = [],None
                for start,stop in tier.HOUR.robust.intervals(normal):
                    omitted = tier.HOUR.robust.without(normal,start,stop)
                    r,rows,orders = evaluate(days,clocks,a,c,omitted,base)
                    r.update(start=start,through=stop,transfers=orders['outer'])
                    outcomes.append(r)
                    if worst is None or r['relative'] < worst['relative']:
                        worst = r
                        books[n][c]['omitted'] = rows
                results[n][c].update(worst=worst,omissions=outcomes)
            if tier.passes({c:r['worst']['gates'] for c,r in results[n].items()}):
                passed.append(n)
        grids = {'layer':LAYERS,'v7_clock':CLOCKS,'v7_scale':RESERVES}
        neighbors = {n:[k for k,t in CASES.items() if sum(abs(g.index(t[f])-g.index(s[f]))
                      for f,g in grids.items()) == 1] for n,s in CASES.items()}
        jm8_v11.write_frozen(RUN/'ledger.json',books)
        report(results,passed)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,
                      protocol_sha256=Z1.digest(RUN/'protocol.json'),candidates=results,history_pass=history,
                      admitted=passed,neighbors=neighbors,
                      artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json','daily_inputs.json')}))
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
