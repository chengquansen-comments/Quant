"""Run the fixed/volatility × opening switch × weekend retention factorial."""

from collections import defaultdict
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11
from . import z2_joint_order_long_inputs as feed
from .backtest_catalog import catalog_lock, read_json

j=feed.joint
x,e=j.x,j.e
INPUTS,FIRST=feed.RUN,feed.FIRST
RUN=INPUTS.with_name('z2-joint-order-long-0800-verified_20261211')
ID,VERSION='z2-joint-order-long','0.1.0'
FLAGS=((False,False),(True,False),(False,True),(True,True))
MODES={f'{style}-{i}':(style,a,b) for style in ('fixed','vol') for i,(a,b) in enumerate(FLAGS)}
PERIODS=(('早段',FIRST,'2026-09-30'),('中段','2026-09-30','2026-11-25'),('尾段','2026-11-25',e.LAST))


def label(n):
    return f'z2-long-{n}@{VERSION}'


def morning_targets(targets, benchmark, end, crypto):
    """Use 08:00 Beijing, preserving the authorized net target through reference fills."""
    translated={}; origin={}
    for original,orders in sorted(targets.items()):
        t=(original//j.DAY+1)*j.DAY
        assert all(t<deadline for _,_,_,deadline in orders) and t>original
        if t>=end:
            continue
        advanced=defaultdict(float)
        for t_ref,rows in benchmark.items():
            if original<=t_ref<t:
                for asset,qty,_,_ in rows:
                    advanced[asset]+=qty
        translated[t]=[(s,q-advanced[s],anchor,t+j.DAY if crypto else deadline) for s,q,anchor,deadline in orders]
        origin[t]=original
    return translated,origin


class Minutes:
    def __init__(self, data, start, tick):
        self.data,self.start,self.tick=data,start,tick

    def __getitem__(self, t):
        if t=='tick':
            return self.tick
        i,rem=divmod(t-self.start,feed.MINUTE)
        if rem or not 0<=i<len(self.data):
            raise KeyError(t)
        return (t,*self.data[i])


def v7_records(previous, tail, clocks, saved):
    archive_end=previous['book']['ledger'][-1]['date']
    late_first='2026-11-25'
    assert archive_end==late_first and tail['book'][0]['date']==late_first
    book={r['date']:r for r in previous['book']['ledger'] if r['date']>=FIRST}
    book.update({r['date']:r for r in tail['book'] if r['date']>archive_end})
    market={d:m for d,m in previous['market'].items() if d>=FIRST}
    market.update({d:m for d,m in tail['market'].items() if d>archive_end})
    orders=defaultdict(list)
    for o in (*previous['orders'],*tail['orders']):
        if o['date']>FIRST:
            orders[o['date']].append(o)
    seeds,_,_=j.infer_seeds(previous,'2026-07-29','2026-11-18')
    observations={}; open_close={}; targets=defaultdict(list); reference=defaultdict(list); funds=defaultdict(list)
    active=set()
    def marks(stamp):
        return {s:float(q[str(stamp)]) for s,q in saved['marks'].items()}
    observations[clocks[FIRST][1]]=marks(clocks[FIRST][1])
    for s,rows in saved['funding'].items():
        for f in rows:
            time=int(f['fundingTime'])
            funds[time-time%j.MINUTE].append((time,s,float(f['fundingRate']),float(f['markPrice'])))
    days=sorted(book)
    for prev,d in zip(days,days[1:]):
        before=clocks[prev][1]
        opening,closing=clocks[d]
        open_close[d]=(opening,closing)
        if d<=archive_end:
            observations[opening]=marks(opening)
            observations[closing]=marks(closing)
        else:
            folder=j.v7.weather.REPORTS/f"v7_{d.replace('-','')}_close_inputs"
            raw=read_json(folder/'binance_completed_session.json')
            tail_marks=read_json(folder/'fresh_5m_extension.json')
            assert (raw['previous_close'],raw['start'],raw['end'])==(before,opening,closing)
            panels={a+'USDT':{k[0]+300000:float(k[4]) for k in q} for a,q in tail_marks['assets'].items()}
            for stamp in (opening,closing):
                observations[stamp]={s:q[stamp] for s,q in panels.items()}
            for a,q in raw['assets'].items():
                for f in q['fundingRate']:
                    t=int(f['fundingTime'])
                    funds[t-t%j.MINUTE].append((t,a+'USDT',float(f['fundingRate']),float(f['markPrice'])))
        values=defaultdict(float)
        for o in orders[d]:
            if o['signal_date']!=prev or not o['stages']:
                continue
            stage=o['stages'][0]
            if stage['phase']!='pre' or stage['from_minute']!=before:
                continue
            s=o['asset']+'USDT'
            active.add(s)
            slot=j.LAYOUT.index((o['leg'],o['gauge']))
            scale=market[d]['prior_units'][slot]*book[prev]['units']/(seeds[o['gauge']] if o['leg']=='short' else 1.)
            values[s]+=stage['quantity']*scale
            for f in o['fills']:
                assert before<=f['minute']<=closing
                reference[f['minute']].append((s,f['signed_quantity']*scale,f['price'],f['fee']*scale))
        for s,q in values.items():
            targets[before].append((s,q,observations[before][s],closing))
    for t,rows in funds.items():
        unique={(time,s):(rate,price) for time,s,rate,price in rows}
        assert all(unique[time,s]==(rate,price) for time,s,rate,price in rows)
        funds[t]=[(s,*unique[time,s]) for time,s in sorted(unique)]
    return targets,reference,funds,{t:{s:q[s] for s in active} for t,q in observations.items()},open_close,book,tuple(sorted(active)),market


def difference(a,b,key):
    return 100.*(a['portfolio']['overlap'][key]-b['portfolio']['overlap'][key])


def contrasts(results):
    output={}
    for style in ('fixed','vol'):
        output[style]={}
        for c in x.Z1.FEES:
            neither,opening,weekend,both=[results[label(f'{style}-{i}')][c] for i in range(4)]
            output[style][c]={}
            for tag,n,o in (('仅加开盘改单',opening,neither),('已有周末续挂再加开盘改单',both,weekend),
                            ('仅加周末续挂',weekend,neither),('已有开盘改单再加周末续挂',both,opening)):
                output[style][c][tag]=dict(terminal_pp=difference(n,o,'total'),drawdown_pp=difference(n,o,'drawdown'),
                        partitions={k:100.*(n['portfolio'][k]['total']-o['portfolio'][k]['total']) for k,*_ in PERIODS})
    output['vol_minus_fixed']={str(i):{c:dict(terminal_pp=difference(results[label(f'vol-{i}')][c],results[label(f'fixed-{i}')][c],'total'),
        drawdown_pp=difference(results[label(f'vol-{i}')][c],results[label(f'fixed-{i}')][c],'drawdown')) for c in x.Z1.FEES} for i in range(4)}
    return output


def run():
    finish=e.LAST
    manifest=INPUTS/'market_manifest_native.json'
    saved=read_json(manifest)
    tape_path=INPUTS/'minute_tape.npz'
    assert x.Z1.digest(tape_path)==saved['minute_tape_sha256']
    official=read_json(e.RUN/'ledger.json')
    ext=read_json(e.RUN/'v7_extension.json')['books']
    tail=read_json(j.DATA/'v7_order_inputs.json')
    evidence=x.b.D.ROUTE.source_files((j.RUN,e.RUN,x.b.RUN,x.b.D.RESEARCH.P.RUN,x.b.D.CLOCK.AUDIT))
    for p in (Path(__file__),Path(feed.__file__),Path(j.__file__),manifest,tape_path,j.DATA/'v7_order_inputs.json'):
        evidence[p]=x.Z1.digest(p)
    evidence.update({x.Z1.REPO/p:h for p,h in tail['sources'].items()})
    x.Z1.verify_hashes(evidence)
    frozen=read_json(j.RUN/'protocol.json')
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=x.BASE,variants={label(n):v for n,v in MODES.items()},
        windows=dict(full=['2021-10-06',finish],execution=[FIRST,finish],partitions=PERIODS),capital=frozen['capital'],
        costs=frozen['costs'],parameters=frozen['parameters']|{'submission_local':'08:00 Asia/Shanghai'},
        execution='原日线授权在收盘完成时计算，首挂推到下一北京时间08:00。届时按仍未完成的授权目标和实际库存计算委托。'
                  '次常规开盘复核并改单，周五日线授权对应周六08:00首挂，可保留到周二08:00，每天08:00用原日线目标重核。'
                  '盘口代理及成交证据继续使用冻结分钟规则。',
        scoring='固定偏离与波动率偏离各做开盘改单及周末续挂的二乘二回放。逐组披露相对于匹配组的期末及回撤百分点。',
        data_visibility=dict(evidence_class='已见历史，缺真实队列',sources={p.relative_to(x.Z1.REPO).as_posix():h for p,h in evidence.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        with np.load(tape_path) as market:
            minutes={s:Minutes(market[s],feed.START,float(saved['filters'][s]['PRICE_FILTER']['tickSize'])) for s in market.files}
        ctx,plans,prices,_=e.targets_and_prices(read_json(e.RUN/'hype_extension.json'))
        snapshot=read_json(x.b.RUN/'ledger.json')
        anchors=read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
        archive=read_json(x.b.D.CLOCK.AUDIT/'v7_input_export.json')
        days=x.r.days_between(x.r.FIRST,finish)
        clocks=x.PH.F.schedule(min(snapshot['clocks']),finish)
        dates=days,clocks,snapshot['portfolio_start']
        basket,checks,levels=e.setup_week(prices,days)
        cv=j.offsets({s:{d:q[0] for d,q in panel.items()} for s,panel in prices.items()},
                    {d:x.r.closes(d) for d in days},*j.VOL['crypto'])
        results={x.BASE:{},**{label(n):{} for n in MODES}}; history={}
        for c,old in archive.items():
            parent=plans[c][x.PARENT]
            raw=e.replay(ctx[c],parent,x.BASE)
            anchor=anchors[c]|{'crypto_hour':raw['hourly']}
            pair=e.rebind(x.r.fixed_pair,LAST=finish)(c,anchor,sorted(clocks),clocks,ext[c],prices,anchor['v7_existing'])
            cash={o['timestamp']:o['target'] for o in pair['crypto_orders']}
            vcash={o['timestamp']:o['target'] for o in pair['v7_orders']}
            week=x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
            base=x.evaluate(raw,{'semi':pair['semi']},dates,cash,week,c,anchor)
            assert all(x.b.matches(base[k],official[c][x.BASE][k]) for k in ('crypto','portfolio'))
            ct,cr,cf,cm,eq,fee=j.crypto_records(ctx[c],parent,feed.START,feed.END)
            st,sr,sf,sm,oc,sbook,assets,positions=v7_records(old,tail['scenario'][c],clocks,saved)
            ct,ct_origin=morning_targets(ct,cr,feed.END,True)
            st,st_origin=morning_targets(st,sr,clocks[finish][1],False)
            monday_clock=SimpleNamespace(fromtimestamp=lambda stamp,tz:datetime.fromtimestamp(stamp-4*3600,tz))
            simulate_crypto=e.rebind(j.simulate,datetime=monday_clock)
            vg={z['date']:z['nav'] for z in ext[c]['book']['ledger']}
            vv=j.offsets({'V7':vg},{d:v[1] for d,v in clocks.items()},*j.VOL['V7'])
            rate=.002 if c=='main' else .004
            capacity=.01 if c=='main' else .005
            # Four unique sleeve paths suffice for eight joint combinations.
            cache_crypto={};cache_semi={}
            for style,w in ((s,w) for s in ('fixed','vol') for w in (False,True)):
                shift,flow=simulate_crypto(feed.START,feed.END,tuple(ctx[c][5]),minutes,ct,cr,cf,(),cm,
                   offset=lambda t,s:cv[ct_origin[t],s] if style=='vol' else .0025,fee=fee,participation=capacity,weekend=w)
                cache_crypto[style,w]=(j.raw_crypto(raw,shift,eq,cm,feed.START),flow)
            for style,switch in ((s,w) for s in ('fixed','vol') for w in (False,True)):
                shift,flow=j.simulate(clocks[FIRST][1],clocks[finish][1],assets,minutes,st,sr,sf,
                   {v[0] for v in oc.values()} if switch else (),sm,
                   offset=lambda t,s:vv[st_origin[t],'V7'] if style=='vol' else .005,fee=rate,participation=capacity,weekend=False)
                book=ext[c]|{'recent_market':positions}
                cache_semi[style,switch]=(j.corrected_semi(book,clocks,shift,sm,oc,sbook,vcash,c),flow)
            history[c]={}
            for n,params in [(x.BASE,None),*MODES.items()]:
                if params is None:
                    combo=base
                    measures=(None,None)
                    key=x.BASE
                else:
                    style,reprice,weekend=params
                    current,clog=cache_crypto[style,weekend]
                    semi,slog=cache_semi[style,reprice]
                    combo=x.evaluate(current,{'semi':semi},dates,cash,week,c,anchor)
                    measures=(j.compact(clog),j.compact(slog))
                    key=label(n)
                metrics={k:x.scoring.metric(combo['portfolio'],base['portfolio'],252.,d,f) for k,d,f in
                         (('full',dates[-1],finish),('overlap',FIRST,finish),*PERIODS)}
                results[key][c]=dict(portfolio=metrics,crypto=measures[0],semiconductor=measures[1],outer_transfers=len(combo['outer']))
                history[c][key]=combo['portfolio']
            history[c]['crypto_flows']={f'{s}-{int(w)}':v[1] for (s,w),v in cache_crypto.items()}
            history[c]['semiconductor_flows']={f'{s}-{int(w)}':v[1] for (s,w),v in cache_semi.items()}
            print(c,'长窗八组完整组合已完成',flush=True)
        compare=contrasts(results)
        render(results,compare)
        jm8_v11.write_frozen(RUN/'ledger.json',history)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,baseline=x.BASE,
            results=results,contrasts=compare,protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={p:x.Z1.digest(RUN/p) for p in ('report.md','ledger.json')}))


def render(results, compare):
    lines=[f'# Z2 长窗挂单因子对照 `{ID}@{VERSION}`','',
           '2026-07-29 到 2026-12-10 共同收盘使用原生合约分钟执行代理。此前净值来自已逐日核对的正式基准。'
           '首挂统一为收盘之后第一个北京时间 08:00。固定参数与波动率公式沿用上一轮。'
           '冻结原日线授权与现金保护，存量敞口随模拟成交、费用和资金费递推。','',
           '| 方案 | 成本 | 长窗收益 | 长窗回撤 | 长窗期末相对正式 | 全窗回撤 | 加密完成率 | V7完成率 |',
           '|---|---|---:|---:|---:|---:|---:|---:|']
    for n,by in results.items():
        for c,q in by.items():
            a=q['portfolio']['overlap']; b=q['portfolio']['full']
            fills=['—' if q[k] is None or q[k]['completion'] is None else f"{q[k]['completion']:.2%}" for k in ('crypto','semiconductor')]
            lines.append(f"| {n} | {c} | {a['total']:+.3%} | {a['drawdown']:.3%} | {a['relative']:+.3%} | {b['drawdown']:.3%} | {' | '.join(fills)} |")
    lines+=['','## 切换增益','',
            '| 偏离 | 成本 | 对照 | 收益差百分点 | 回撤差百分点 | 早段收益差 | 中段收益差 | 尾段收益差 |',
            '|---|---|---|---:|---:|---:|---:|---:|']
    for s in ('fixed','vol'):
        for c,block in compare[s].items():
            for n,a in block.items():
                periods=' | '.join(f"{a['partitions'][k]:+.3f}" for k,*_ in PERIODS)
                lines.append(f"| {s} | {c} | {n} | {a['terminal_pp']:+.3f} | {a['drawdown_pp']:+.3f} | {periods} |")
    lines+=['','回撤差为负表示改善。分段用于检查路径敏感性，三个阶段也共享之前累积的仓位状态。'
             '分钟整根越价和反方向成交量比例是历史代理，盘口排队和实际订单接受待独立验证。','']
    atomic_write(RUN/'report.md',('\n'.join(lines)).encode())


if __name__=='__main__':
    run()
