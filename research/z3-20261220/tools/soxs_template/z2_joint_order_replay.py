"""Feed path-dependent passive fills into both Z2 sleeves and their capital allocator."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from math import fsum, isclose, log
from pathlib import Path
from statistics import stdev

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_joint_order_market as feed, z2_joint_order_v7_inputs as v7
from .backtest_catalog import catalog_lock, read_json
from .z1_execution_capacity_audit import LAYOUT, infer_seeds

x, e, DATA = feed.official.x, feed.official, feed.RUN
RUN = DATA.with_name('z2-joint-order-replay-verified_20261211')
ID, VERSION = 'z2-joint-order-replay', '0.1.0'
MODES = {'close':(False,False,False),'open-switch':(True,False,False),
         'weekend':(False,True,False),'both':(True,True,False),
         'vol-close':(False,False,True),'vol-both':(True,True,True)}
VOL = {'V7':(.20,.0025,.01),'crypto':(.12,.001,.006)}
MINUTE, HOUR, DAY = feed.MINUTE, e.HOUR, 24*e.HOUR
EPS=1e-10


@dataclass
class Order:
    remaining: float
    price: float
    quote_at: int
    expires: int
    anchor: float
    friday: bool


def quantize(price, interval, buy):
    step=Decimal(str(interval))
    return float((Decimal(str(price))/step).to_integral_value(rounding=ROUND_FLOOR if buy else ROUND_CEILING)*step)


def passive_price(anchor, opening, buy, offset, tick):
    # Opening print is a historical quote proxy. Crossing orders get no opening-minute fill.
    raw=anchor*(1.-offset if buy else 1.+offset)
    valid=min(raw,opening-tick) if buy else max(raw,opening+tick)
    return quantize(valid,tick,buy)


def simulate(start, end, symbols, tape, targets, reference, funds, switches, observations,
             *, offset, fee, participation, weekend):
    delta=dict.fromkeys(symbols,0.)
    cash=0.
    working={}
    paths={}; fills=[]; adjustments=[]
    submitted=0.; expired=0.; funding=0.
    for t in range(start,end+MINUTE,MINUTE):
        if t in observations:
            marks=observations[t]
            paths[t]=(cash+fsum(delta[s]*marks[s] for s in symbols),dict(delta))
        if t==end:
            break
        for s,rate,basis in funds.get(t,()):
            payment=delta.get(s,0.)*basis*rate
            cash-=payment
            funding+=payment
        for s in list(working):
            if working[s].expires<=t:
                expired+=abs(working.pop(s).remaining)*tape[s][t][1]
        for s,desired,anchor,deadline in targets.get(t,()):
            request=desired-delta[s]
            parked=working.pop(s,None)
            if abs(request)<=EPS:
                if parked:
                    expired+=abs(parked.remaining)*anchor
                continue
            stamp=datetime.fromtimestamp(t/1000,timezone.utc).date()
            friday=weekend and stamp.weekday()==4
            if parked and parked.friday and parked.remaining*request>0.:
                # A fresh daily authorization may keep or shrink Friday's residual.
                admitted=min(abs(parked.remaining),abs(request))
                expired+=(abs(parked.remaining)-admitted)*anchor
                parked.remaining=admitted if request>0 else -admitted
                working[s]=parked
                adjustments.append(dict(time=t,asset=s,kind='周末重核',remaining=parked.remaining))
                continue
            if parked:
                expired+=abs(parked.remaining)*anchor
            if friday:
                deadline=t+3*DAY
            depth=offset(t,s)
            price=passive_price(anchor,tape[s][t][1],request>0.,depth,tape[s]['tick'])
            working[s]=Order(request,price,t,deadline,anchor,friday)
            submitted+=abs(request)*anchor
            adjustments.append(dict(time=t,asset=s,kind='新挂单',remaining=request,requested_offset=depth))
        if t in switches:
            for s,w in working.items():
                w.price=passive_price(w.anchor,tape[s][t][1],w.remaining>0.,0.,tape[s]['tick'])
                w.quote_at=t
                adjustments.append(dict(time=t,asset=s,kind='常规开盘改单',remaining=w.remaining))
        for s,q,price,charge in reference.get(t,()):
            delta[s]-=q
            cash+=q*price+charge
        for s in list(working):
            order=working[s]
            if t<=order.quote_at or t+MINUTE>=order.expires:
                continue
            _,_,high,low,_,volume,taker=tape[s][t]
            buy=order.remaining>0.
            available=volume-taker if buy and high<order.price else taker if not buy and low>order.price else 0.
            amount=min(abs(order.remaining),participation*available)
            if amount<=EPS:
                continue
            q=amount if buy else -amount
            charge=abs(q)*order.price*fee
            cash-=q*order.price+charge
            delta[s]+=q
            order.remaining-=q
            fills.append(dict(time=t+MINUTE,asset=s,quantity=q,price=order.price,fee=charge,anchor=order.anchor))
            if abs(order.remaining)<=EPS:
                working.pop(s)
    marked=observations[end]
    return paths,dict(fills=fills,adjustments=adjustments,submitted=submitted,expired=expired,
                      final_orders={s:w.remaining*marked[s] for s,w in working.items()},funding=funding)


def indexed(data):
    return {s:{**{r[0]:r for r in rows},'tick':float(data['filters'][s]['PRICE_FILTER']['tickSize'])}
            for s,rows in data['prices'].items()}


def crypto_records(ctx, plan, start, end):
    cfg,c,slip,_,_,market,opts,_,_,build,_=ctx
    book,audit=build()(market,plan[1],slip,parent_targets=cfg['parent'],audit_start=start-HOUR,
                        audit_stop=end,**opts)
    assert book['status']=='complete' and not audit['alerts']
    reference=defaultdict(list); targets=defaultdict(list); funds=defaultdict(list); close_marks=defaultdict(dict)
    changes=defaultdict(dict)
    for fill in book['fills']:
        stamp=fill['timestamp']; s=fill['symbol']
        if start<=stamp<end:
            assert (stamp-start)%DAY==0
            reference[stamp].append((s,fill['delta'],fill['price'],fill['fee']))
            changes[stamp][s]=changes[stamp].get(s,0.)+fill['delta']
    for s,rows in market.items():
        for t,_,_,_,_,mark,rate,basis in rows:
            if start<=t+HOUR<=end:
                close_marks[t+HOUR][s]=mark
            if start<=t<end and rate:
                funds[t].append((s,rate,basis))
    # Each authorized daily point reconciles old residuals even on days with zero benchmark turnover.
    for t in range(start,end,DAY):
        for s in market:
            targets[t].append((s,changes[t].get(s,0.),close_marks[t][s],t+DAY))
    equity={a['timestamp']+HOUR:a['closing']['equity'] for a in audit['audit'] if a['timestamp']+HOUR>=start}
    return targets,reference,funds,dict(close_marks),equity,opts['fee']


def v7_records(vdata, old, minute):
    seeds,_,_=infer_seeds(old,'2026-07-29','2026-11-18')
    book={r['date']:r for r in vdata['book']}
    sessions=sorted(book)
    observed={}; open_close={}; targets=defaultdict(list); reference=defaultdict(list); funds=defaultdict(list)
    active=set()
    for d in sessions[1:]:
        frame=read_json(v7.weather.REPORTS/f"v7_{d.replace('-','')}_close_inputs"/'binance_completed_session.json')
        tape=read_json(v7.weather.REPORTS/f"v7_{d.replace('-','')}_close_inputs"/'fresh_5m_extension.json')
        before,open_at,end=(frame[k] for k in ('previous_close','start','end'))
        prices={a+'USDT':{r[0]+300000:float(r[4]) for r in rows} for a,rows in tape['assets'].items()}
        for stamp in (open_at,end):
            observed[stamp]={s:q[stamp] for s,q in prices.items()}
        if not open_close:
            # No execution change before the common opening valuation.
            q=vdata['market'][sessions[0]]['close_signed_quantity']
            n=vdata['market'][sessions[0]]['close_signed_notional']
            observed[before]={s:n[s.removesuffix('USDT')]/q[s.removesuffix('USDT')]
                if q.get(s.removesuffix('USDT'),0.) else minute[s][before][1] for s in prices}
        open_close[d]=(open_at,end)
        prev=sessions[sessions.index(d)-1]
        for a,rows in frame['assets'].items():
            for f in rows['fundingRate']:
                t=int(f['fundingTime'])
                slot=t-t%MINUTE
                funds[slot].append((a+'USDT',float(f['fundingRate']),float(f['markPrice'])))
        aggregate=defaultdict(float)
        for o in vdata['orders']:
            if o['date']!=d or o['signal_date']!=prev or not o['stages']:
                continue
            st=o['stages'][0]
            if st['phase']!='pre' or st['from_minute']!=before:
                continue
            s=o['asset']+'USDT'
            active.add(s)
            i=LAYOUT.index((o['leg'],o['gauge']))
            unit=vdata['market'][d]['prior_units'][i]*book[prev]['units']/(seeds[o['gauge']] if o['leg']=='short' else 1.)
            aggregate[s]+=st['quantity']*unit
            for f in o['fills']:
                assert before<=f['minute']<=end
                reference[f['minute']].append((s,f['signed_quantity']*unit,f['price'],f['fee']*unit))
        for s,qty in aggregate.items():
            targets[before].append((s,qty,observed[before][s],end))
    # Daily snapshots include all other V7 holdings. Only active authorized legs enter the difference book.
    return dict(targets),dict(reference),dict(funds),{t:{s:q[s] for s in active} for t,q in observed.items()},open_close,book,tuple(sorted(active))


def raw_crypto(reference, charge, equity, marks, start):
    panel=reference['hourly'].copy()
    first=x.PH.CRYPTO_START
    for stamp,(pnl,positions) in charge.items():
        offset=(stamp-first)//HOUR
        normal=equity[stamp]
        base_nav,base_gross=panel[offset]
        changed=normal+pnl
        assert changed>0.
        gross=(base_gross*normal+fsum(positions[s]*marks[stamp][s] for s in positions))/changed
        assert gross>=-1e-8
        panel[offset]=(base_nav*changed/normal,max(0.,gross))
    assert isclose(panel[(start-first)//HOUR][0],reference['hourly'][(start-first)//HOUR][0],rel_tol=1e-11)
    return reference|{'hourly':panel}


def corrected_semi(vdata, schedule, asset_paths, obs, open_close, book, orders, cost):
    originals={r['date']:r for r in vdata['book']['ledger']}
    quoted={t:value for d,(opening,closing) in schedule.items() for t,value in
            ((opening,(originals[d]['before_open'],originals[d]['gross_open_before'])),
             (closing,(originals[d]['nav'],originals[d]['gross_close'])))}
    previous=dict(zip(sorted(book)[1:],sorted(book)))
    for d,(opening,closing) in open_close.items():
        row=book[d]
        for stamp,key,gross_key,holding_key,unit in (
              (opening,'before_open','gross_open_before','open_signed_quantity',book[previous[d]]['units']),
              (closing,'nav','gross_close','close_signed_quantity',row['units'])):
            change,positions=asset_paths[stamp]
            equity=row[key]+change
            assert equity>0.
            qty=vdata['recent_market'][d][holding_key]
            inc=0.
            for s,v in positions.items():
                ref=qty.get(s.removesuffix('USDT'),0.)*unit
                inc+=(abs(ref+v)-abs(ref))*obs[stamp][s]
            gross=(row[gross_key]*row[key]+inc)/equity
            quoted[stamp]=(equity,max(0.,gross))
    marks,_=x.r.nightly({},quoted,orders,x.Z1.FEES[cost])
    return {d:marks[t[1]] for d,t in schedule.items()}


def offsets(series, clock, multiplier, low, high):
    answer={}
    for s,prices in series.items():
        days=sorted(prices)
        daily=[log(prices[b]/prices[a]) for a,b in zip(days,days[1:])]
        for i in range(20,len(days)):
            d=days[i]
            if d in clock:
                answer[clock[d],s]=min(high,max(low,multiplier*stdev(daily[i-20:i])))
    return answer


def compact(logbook):
    fills=logbook['fills']
    amount=fsum(abs(f['quantity'])*f['anchor'] for f in fills)
    return dict(requested=logbook['submitted'],filled=amount,expired=logbook['expired'],
                count=len(fills),fees=fsum(f['fee'] for f in fills),funding_difference=logbook['funding'],
                completion=amount/logbook['submitted'] if logbook['submitted'] else None,
                pending_notional=fsum(abs(v) for v in logbook['final_orders'].values()),
                mean_offset=fsum(o['requested_offset'] for o in logbook['adjustments'] if 'requested_offset' in o)
                  /max(1,sum('requested_offset' in o for o in logbook['adjustments'])))


def name(mode):
    return f'z2-joint-order-{mode}@{VERSION}'


def run():
    official=read_json(e.RUN/'ledger.json')
    ext=read_json(e.RUN/'v7_extension.json')['books']
    native_v7=read_json(DATA/'v7_order_inputs.json')['scenario']
    previous=x.b.D.ROUTE.source_files((e.RUN,x.b.RUN,x.b.D.RESEARCH.P.RUN,x.b.D.CLOCK.AUDIT))
    for p in (Path(__file__),Path(feed.__file__),Path(v7.__file__),DATA/'minute_tape.json',DATA/'v7_order_inputs.json'):
        previous[p]=x.Z1.digest(p)
    x.Z1.verify_hashes(previous)
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=x.BASE,variants={name(n):v for n,v in MODES.items()},
       windows=dict(full=['2021-10-06',e.LAST],execution=[v7.FIRST,e.LAST]),capital=100000,
       costs=dict(portfolio=x.Z1.FEES,v7={'main':.002,'stress':.004},crypto_fee=.0005),
       parameters=dict(fixed={'V7':.005,'crypto':.0025},volatility=VOL,lookback_days=20,
                       minimum_cross_capacity={'main':.01,'stress':.005}),
       execution='收盘挂单、次常规开盘复核余额，周五可按既有日线额度延续至周一。日线波动率只影响新挂单偏离。'
                 '晚于挂单的完整分钟严格穿价才按对手量估成交。守住原临时现金与周保护排程，倒波动组合调拨重算。',
       scoring='从已核对的Z2净值叠加两子仓的期货持仓、资金费和成交费用差；比较残余仓位与净值、回撤。原窗外本次无分钟模型。',
       data_visibility=dict(evidence_class='已见历史，缺盘口队列',sources={p.relative_to(x.Z1.REPO).as_posix():h for p,h in previous.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        minute=indexed(read_json(DATA/'minute_tape.json'))
        ctx,plans,prices,_=e.targets_and_prices(read_json(e.RUN/'hype_extension.json'))
        snapshot=read_json(x.b.RUN/'ledger.json')
        anchors=read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
        archive=read_json(x.b.D.CLOCK.AUDIT/'v7_input_export.json')
        days=x.r.days_between(x.r.FIRST,e.LAST)
        clocks=x.PH.F.schedule(min(snapshot['clocks']),e.LAST)
        dates=days,clocks,snapshot['portfolio_start']
        basket,checks,levels=e.setup_week(prices,days)
        cv=offsets({s:{d:q[0] for d,q in p.items()} for s,p in prices.items()},
                   {d:x.r.closes(d) for d in days},*VOL['crypto'])
        results={x.BASE:{},**{name(n):{} for n in MODES}}; history={}
        for c in archive:
            parent=plans[c][x.PARENT]
            raw=e.replay(ctx[c],parent,x.BASE)
            anchor=anchors[c]|{'crypto_hour':raw['hourly']}
            pair=e.rebind(x.r.fixed_pair,LAST=e.LAST)(c,anchor,sorted(clocks),clocks,ext[c],prices,anchor['v7_existing'])
            cash={o['timestamp']:o['target'] for o in pair['crypto_orders']}
            vcash={o['timestamp']:o['target'] for o in pair['v7_orders']}
            week=x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
            base=x.evaluate(raw,{'semi':pair['semi']},dates,cash,week,c,anchor)
            for k in ('crypto','portfolio'):
                assert x.b.matches(base[k],official[c][x.BASE][k])
            assert x.r.closes(e.LAST)<feed.END
            ct,cr,cf,cm,eq,fee=crypto_records(ctx[c],parent,feed.START,feed.END)
            st,sr,sf,sm,oc,sbook,assets=v7_records(native_v7[c],archive[c],minute)
            vg={r['date']:r['nav'] for r in ext[c]['book']['ledger']}
            vv=offsets({'V7':vg},{d:v[1] for d,v in clocks.items()},*VOL['V7'])
            rate=.002 if c=='main' else .004
            capacity=.01 if c=='main' else .005
            base_marks=base['portfolio']
            for n, (reprice,weekend,use_vol) in [(x.BASE,(False,False,False)),*MODES.items()]:
                if n==x.BASE:
                    out=base; cmemo=smemo={}
                    label=n
                else:
                    cshift,cflow=simulate(feed.START,feed.END,tuple(ctx[c][5]),minute,ct,cr,cf,(),cm,
                        offset=lambda t,s:cv[t,s] if use_vol else .0025,fee=fee,participation=capacity,weekend=weekend)
                    sshift,sflow=simulate(clocks[v7.FIRST][1],clocks[e.LAST][1],assets,minute,st,sr,sf,
                        {v[0] for v in oc.values()} if reprice else (),sm,
                        offset=lambda t,s:vv[t,'V7'] if use_vol else .005,fee=rate,participation=capacity,weekend=False)
                    replaced=raw_crypto(raw,cshift,eq,cm,feed.START)
                    vbook=ext[c]|{'recent_market':native_v7[c]['market']}
                    new_semi=corrected_semi(vbook,clocks,sshift,sm,oc,sbook,vcash,c)
                    out=x.evaluate(replaced,{'semi':new_semi},dates,cash,week,c,anchor)
                    cmemo,smemo=compact(cflow),compact(sflow)
                    label=name(n)
                    history.setdefault(c,{})[label]=dict(crypto=cflow,semiconductor=sflow,portfolio=out['portfolio'])
                metrics={k:x.scoring.metric(out['portfolio'],base_marks,252.,d,e.LAST) for k,d in
                         (('full',dates[-1]),('overlap',v7.FIRST))}
                results[label][c]=dict(portfolio=metrics,crypto=cmemo,semiconductor=smemo,
                                        outer_transfers=len(out['outer']))
                print(c,label,'组合账本完成',flush=True)
        render(results)
        jm8_v11.write_frozen(RUN/'ledger.json',history)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,baseline=x.BASE,results=results,
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={p:x.Z1.digest(RUN/p) for p in ('report.md','ledger.json')}))


def render(results):
    lines=[f'# Z2 组合挂单与波动率偏离研究 `{ID}@{VERSION}`','',
           '基准为正式 Z2 v1.3.0。完整账本保留 2021-10-06 至 2026-11-25 已冻结历史。新增执行模型覆盖 2026-11-25 至 2026-12-10。'
           '以子仓参考持仓为基础累积成交与资金费差额，未成交的敞口随市场估值。外层以修正净值重新运行原倒波动调拨规则。', '',
           '| 方案 | 成本 | 覆盖窗组合收益 | 覆盖窗回撤 | 全窗终值差 | 全窗回撤 | 加密完成率 | V7完成率 | 加密／V7平均偏离 |',
           '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for n,by in results.items():
        for c,r in by.items():
            a,b=r['portfolio']['overlap'],r['portfolio']['full']
            legs=(r['crypto'],r['semiconductor'])
            f=['—' if t.get('completion') is None else f"{t['completion']:.2%}" for t in legs]
            o='/'.join('—' if not t else f"{t['mean_offset']:.2%}" for t in legs)
            lines.append(f"| {n} | {c} | {a['total']:+.3%} | {a['drawdown']:.3%} | {b['relative']:+.3%} | {b['drawdown']:.3%} | "
                         f"{f[0]} | {f[1]} | {o} |")
    lines+=['','加密用各币20日完成收益的样本标准差乘0.12，偏离限制在0.1%至0.6%。V7用子仓20个共同收盘净值的同类波动乘0.20，限制在0.25%至1%。'
            '固定档为加密0.25%、V7 0.5%。V7改单最多回到原收盘锚价，经开盘成交代理判断限价方向。'
            'V7活动腿复用已冻结的前收意图，其余持仓继承原路径。采用分钟整根越价与对手方向成交量比例，盘口接受、实际排队和额外滑点仍需独立验证。','']
    atomic_write(RUN/'report.md',('\n'.join(lines)).encode())


if __name__=='__main__':
    run()
