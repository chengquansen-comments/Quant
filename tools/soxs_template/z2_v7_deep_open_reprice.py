"""Compare V7 2% morning limits and two opening reprices on the frozen Z2 window."""

from bisect import bisect_left
from math import fsum
from pathlib import Path

import numpy as np

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_joint_order_long as long
from .backtest_catalog import catalog_lock, read_json

j,x,e=long.j,long.x,long.e
ID,VERSION='z2-v7-deep-open-reprice','0.1.0'
RUN=long.RUN.parent/f'{ID}_20261211'
CONTROL=f'z2-v7-vol-hold@{VERSION}'
CASES={CONTROL:(None,None),f'z2-v7-deep-open-half@{VERSION}':(.02,.005),
       f'z2-v7-deep-open-zero@{VERSION}':(.02,0.)}


def with_open_offset(offset):
    def price(anchor, opening, buy, depth, tick):
        return j.passive_price(anchor,opening,buy,offset if depth==0. else depth,tick)
    return e.rebind(j.simulate,passive_price=price)


def activity(logbook, open_close):
    outcome=j.compact(logbook)
    sessions=sorted(open_close.values(),key=lambda v:v[1])
    ends=[end for _,end in sessions]
    pre,regular=[],[]
    for f in logbook['fills']:
        opening,_=sessions[bisect_left(ends,f['time'])]
        (pre if f['time']<opening else regular).append(abs(f['quantity'])*f['anchor'])
    slip=fsum(f['quantity']*(f['price']-f['anchor'])+f['fee'] for f in logbook['fills'])
    return outcome|dict(before_open=fsum(pre),after_open=fsum(regular),
                        anchor_cost_bps=10000.*slip/outcome['filled'] if outcome['filled'] else None,
                        repriced=sum(o['kind']=='常规开盘改单' for o in logbook['adjustments']))


def run():
    manifest=long.INPUTS/'market_manifest_native.json'
    tape_path=long.INPUTS/'minute_tape.npz'
    saved=read_json(manifest)
    assert x.Z1.digest(tape_path)==saved['minute_tape_sha256']
    frozen=read_json(long.RUN/'protocol.json')
    official=read_json(e.RUN/'ledger.json')
    archived=read_json(long.RUN/'ledger.json')
    ext=read_json(e.RUN/'v7_extension.json')['books']
    tail=read_json(j.DATA/'v7_order_inputs.json')['scenario']
    hashes=x.b.D.ROUTE.source_files((long.RUN,j.RUN,e.RUN,x.b.RUN,x.b.D.RESEARCH.P.RUN,x.b.D.CLOCK.AUDIT))
    for p in (Path(__file__),Path(long.__file__),Path(j.__file__),manifest,tape_path,j.DATA/'v7_order_inputs.json'):
        hashes[p]=x.Z1.digest(p)
    hashes.update({x.Z1.REPO/p:h for p,h in frozen['data_visibility']['sources'].items()})
    x.Z1.verify_hashes(hashes)
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=long.label('vol-0'),formal_reference=x.BASE,
        variants={n:dict(v7_first_offset=first,v7_open_offset=second) for n,(first,second) in CASES.items()},
        windows=frozen['windows'],capital=frozen['capital'],costs=frozen['costs'],
        parameters=frozen['parameters']|{'crypto_policy':'固定沿用长窗波动率首挂，无周末续挂','anchor':'前一常规收盘标记价'},
        execution='沿用北京时间08:00首挂和冻结日线授权。V7在下一美股常规开盘处理尚未成交的原委托余额。'
                  '两档改单目标分别为相对原前收锚偏离0.5%和0%，再按原模拟盘口约束和价格步长裁剪。'
                  '组合外层根据修改后的子仓净值重算，原加密路径保持配对一致。',
        scoring='先逐日核验正式版与08:00波动率不改单对照。按同窗比较数量完成、分时段成交、成本、组合收益与最大回撤。',
        data_visibility=dict(evidence_class='已见历史，分钟成交代理',sources={p.relative_to(x.Z1.REPO).as_posix():h for p,h in hashes.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        with np.load(tape_path) as market:
            minutes={s:long.Minutes(market[s],long.feed.START,float(saved['filters'][s]['PRICE_FILTER']['tickSize'])) for s in market.files}
        ctx,plans,prices,_=e.targets_and_prices(read_json(e.RUN/'hype_extension.json'))
        snapshot=read_json(x.b.RUN/'ledger.json')
        anchors=read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
        old_v7=read_json(x.b.D.CLOCK.AUDIT/'v7_input_export.json')
        days=x.r.days_between(x.r.FIRST,e.LAST)
        clocks=x.PH.F.schedule(min(snapshot['clocks']),e.LAST)
        dates=days,clocks,snapshot['portfolio_start']
        basket,checks,levels=e.setup_week(prices,days)
        crypto_vol=j.offsets({s:{d:q[0] for d,q in panel.items()} for s,panel in prices.items()},
                            {d:x.r.closes(d) for d in days},*j.VOL['crypto'])
        results={n:{} for n in CASES}; ledger={}
        for c,old in old_v7.items():
            parent=plans[c][x.PARENT]
            raw=e.replay(ctx[c],parent,x.BASE)
            anchor=anchors[c]|{'crypto_hour':raw['hourly']}
            pair=e.rebind(x.r.fixed_pair,LAST=e.LAST)(c,anchor,sorted(clocks),clocks,ext[c],prices,anchor['v7_existing'])
            cash={o['timestamp']:o['target'] for o in pair['crypto_orders']}
            vcash={o['timestamp']:o['target'] for o in pair['v7_orders']}
            week=x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
            base=x.evaluate(raw,{'semi':pair['semi']},dates,cash,week,c,anchor)
            assert all(x.b.matches(base[k],official[c][x.BASE][k]) for k in ('crypto','portfolio'))
            ct,cr,cf,cm,eq,fee=j.crypto_records(ctx[c],parent,long.feed.START,long.feed.END)
            st,sr,sf,sm,oc,sbook,assets,positions=long.v7_records(old,tail[c],clocks,saved)
            ct,ct_origin=long.morning_targets(ct,cr,long.feed.END,True)
            st,st_origin=long.morning_targets(st,sr,clocks[e.LAST][1],False)
            rate=.002 if c=='main' else .004
            capacity=.01 if c=='main' else .005
            cshift,cflow=j.simulate(long.feed.START,long.feed.END,tuple(ctx[c][5]),minutes,ct,cr,cf,(),cm,
                   offset=lambda t,s:crypto_vol[ct_origin[t],s],fee=fee,participation=capacity,weekend=False)
            assert cflow==archived[c]['crypto_flows']['vol-0']
            crypto=j.raw_crypto(raw,cshift,eq,cm,long.feed.START)
            vv=j.offsets({'V7':{z['date']:z['nav'] for z in ext[c]['book']['ledger']}},
                         {d:v[1] for d,v in clocks.items()},*j.VOL['V7'])
            ledger[c]={'shared_crypto':cflow}
            control=None
            for n,(first,second) in CASES.items():
                simulator=j.simulate if second is None else with_open_offset(second)
                switches=() if second is None else {v[0] for v in oc.values()}
                shift,flow=simulator(clocks[long.FIRST][1],clocks[e.LAST][1],assets,minutes,st,sr,sf,switches,sm,
                      offset=lambda t,_:vv[st_origin[t],'V7'] if first is None else first,
                      fee=rate,participation=capacity,weekend=False)
                book=ext[c]|{'recent_market':positions}
                semi=j.corrected_semi(book,clocks,shift,sm,oc,sbook,vcash,c)
                combo=x.evaluate(crypto,{'semi':semi},dates,cash,week,c,anchor)
                if n==CONTROL:
                    assert flow==archived[c]['semiconductor_flows']['vol-0']
                    assert x.b.matches(combo['portfolio'],archived[c][long.label('vol-0')])
                    control=combo['portfolio']
                else:
                    assert all(o['time'] in switches for o in flow['adjustments'] if o['kind']=='常规开盘改单')
                scoped=(('full',dates[-1],e.LAST),('overlap',long.FIRST,e.LAST),*long.PERIODS)
                metrics={k:x.scoring.metric(combo['portfolio'],control,252.,d,f) for k,d,f in scoped}
                results[n][c]=dict(portfolio=metrics,semiconductor=activity(flow,oc),crypto=j.compact(cflow),
                                   portfolio_transfers=len(combo['outer']))
                ledger[c][n]=dict(v7=flow,portfolio=combo['portfolio'])
                print(c,n,'组合对账完成',flush=True)
        render(results)
        jm8_v11.write_frozen(RUN/'ledger.json',ledger)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,baseline=CONTROL,
            results=results,protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={p:x.Z1.digest(RUN/p) for p in ('report.md','ledger.json')}))


def render(results):
    lines=[f'# Z2 V7 深挂与开盘改单 `{ID}@{VERSION}`','',
           '使用 2026-07-29 至 2026-12-10 共同收盘原生窗口。三个方案使用同一条加密波动率执行路径。'
           'V7 分析的是北京时间 08:00 从原收盘锚价偏离的报价，并在下一常规开盘复核余量。', '',
           '| 方案 | 成本 | V7数量完成率 | V7开盘前成交占比 | 已成交锚价费用基点 | 组合收益 | 组合最大回撤 | 相对波动率对照终值 |',
           '|---|---|---:|---:|---:|---:|---:|---:|']
    for n,by in results.items():
        for c,q in by.items():
            a=q['portfolio']['overlap']; v=q['semiconductor']
            lines.append(f"| {n} | {c} | {v['completion']:.2%} | {v['before_open']/v['filled']:.2%} | "
                         f"{v['anchor_cost_bps']:+.2f} | {a['total']:+.3%} | {a['drawdown']:.3%} | {a['relative']:+.3%} |")
    lines+=['','成交锚价费用只统计已成交名义，收益和回撤含实际模拟未成交形成的库存偏差。'
            '开盘限价按原锚价和预设偏离计算，模拟器再用开盘成交代理防止交叉。真实挂牌受理和排队仍待验证。','']
    atomic_write(RUN/'report.md',('\n'.join(lines)).encode())


if __name__=='__main__':
    run()
