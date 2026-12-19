"""Continue the frozen V7-inspired Z2 bottom-entry experiment to December 10."""

from math import exp, fsum, isclose, log
from pathlib import Path
from types import FunctionType, SimpleNamespace

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_bottom_entry_refresh_inputs as inputs
from .backtest_catalog import catalog_lock, read_json

prior, x, LAST, RUN = inputs.prior, inputs.x, inputs.LAST, inputs.RUN
ID, VERSION = 'z2-v7-bottom-extension', '0.1.0'
HOUR=x.PH.HOUR


def rebind(function, **updates):
    return FunctionType(function.__code__,{**function.__globals__,**updates},function.__name__,function.__defaults__)


def crypto_inputs(source, frozen_hype):
    load = rebind(source.old.load_jm8,SNAP=inputs.SNAP,STOP=x.r.closes(LAST))
    groups = list(load())
    env=groups[0][0]
    hype,bars,_,_=source.common.load_markets()
    trades,marks,fees=(frozen_hype[k]['rows'] for k in ('klines','markPriceKlines','fundingRate'))
    assert hype[-1][0]+HOUR==inputs.START
    for series in (trades,marks):
        assert [r[0] for r in series]==list(range(inputs.START,inputs.END,HOUR))
        assert all(r[6]+1==r[0]+HOUR for r in series)
    funding={}
    for row in fees:
        t=round(row['fundingTime']/HOUR)*HOUR
        assert row['symbol']=='HYPEUSDT' and abs(t-row['fundingTime'])<1000 and inputs.START<=t<inputs.END
        funding[t]=(float(row['fundingRate']),float(row['markPrice']))
    assert len(funding)==len(fees) and all(b-a<=8*HOUR for a,b in zip([inputs.START,*funding],[*funding,inputs.END]))
    hype.extend((t[0],float(t[1]),float(t[5]),float(m[1]),float(m[3]),float(m[4]),
                 *funding.get(t[0],(0.,float(m[1])))) for t,m in zip(trades,marks,strict=True))
    for d in x.r.days_between('2026-12-04',LAST):
        end=(x.r.closes(d)-inputs.START)//HOUR
        day=marks[end-24:end]
        assert len(day)==24 and day[-1][6]+1==x.r.closes(d)
        bars.append((d,float(day[-1][4]),max(float(k[2]) for k in day),min(float(k[3]) for k in day),
                     sum(float(t[5]) for t in trades[end-24:end])))
    build=rebind(x.PH.CORE.marks_for_outer,END='2026-12-12')
    market,opts,begin,raw=build(env,source,jm8_v11.verify_selection(),hype,bars,groups)
    assert all([r[0] for r in rows]==list(range(begin,inputs.END,HOUR)) for rows in market.values())
    assert all(max(path)==LAST for path in raw.values())
    return groups,env,market,opts,begin,raw,bars,frozen_hype


def targets_and_prices(frozen_hype):
    panels={}
    p=x.pressure
    inherited=p.probe.peak.study.ANCHOR
    goal_file=p.GOAL.RUN/'ledger.json'
    fresh={}
    def prepare(source):
        result=crypto_inputs(source,frozen_hype)
        groups,env,_,_,_,raw,bars,_=result
        panels.update({s:{d:(p,0.) for d,p,*_ in env['daily'][s]} for s in x.ALTS[:2]})
        panels['HYPEUSDT']={d:(p,0.) for d,p,*_ in bars}
        panels[x.BTC]={d.isoformat():(p,0.) for d,_,p,*_ in env['tape']}
        fresh['tape']=env['tape']
        frozen=read_json(goal_file)
        simple={s:{d:q[0] for d,q in panels[s].items()} for s in (x.BTC,*x.ALTS[:2])}
        early=x.PH.pre.indicators(simple)
        broad=x.PH.ema_flags(env,bars,early)
        moves=x.PH.C.RAMP.quorum.three_day_changes(env,bars)
        pressure=x.PH.C.RAMP.pressure(moves,x.PH.C.RAMP.causal_vol(moves),'vol-late')
        pressure.update({d:v['pressure'] for d,v in early.items() if d<=x.SEAM})
        case=p.GOAL.CASES[inherited]
        assert case['warning']=='both' and not case['btc_transfer']
        for cfg,c,_,_ in groups:
            row=frozen['targets'][c]
            pre,post=row[inherited]
            ref=row[p.BASE][0]|{d:{s:2.*w for s,w in target.items()} for d,target in raw[c].items() if d>x.SEAM}
            flag={d:{'both':early[d]['peak'] and broad[d]} for d in ref if d>=x.PH.pre.START}
            projected=p.GOAL.plan_for(ref,flag,pressure,cfg['states'],{},case)
            assert all(all(isclose(w,projected[d][s],abs_tol=1e-12) for s,w in value.items())
                       for d,value in post.items() if d>x.SEAM)
            row[inherited]=(pre,post|{d:w for d,w in projected.items() if d>max(post)})
        fresh['ledger']=frozen
        return result
    def read(path):
        return fresh['ledger'] if path==goal_file else read_json(path)
    crash=SimpleNamespace(**{**vars(x.PH.crash),'prepare':prepare})
    phase=SimpleNamespace(**{**vars(x.PH),'crash':crash})
    _,_,_,contexts,targets,_,_=rebind(p.prepare,PH=phase,read_json=read)()
    return contexts,targets,panels,fresh['tape']


def replay(context, targets, version):
    cfg,cost,slip,pre,pre_market,market,opts,closes,archive,build,_=context
    stitch=rebind(x.PH.stitch,crash=SimpleNamespace(END=inputs.END))
    return stitch({version:targets},pre,pre_market,cfg,market,opts,build(),closes,archive,cost,slip,x.Z1.FEES[cost])[version]


def setup_week(prices, days):
    market_days=x.r.days_between('2021-09-01',LAST)
    sector={market_days[0]:1.}
    for old,new in zip(market_days,market_days[1:]):
        syms=x.r.prior.alt_names(new)
        sector[new]=sector[old]*exp(fsum(log(prices[s][new][0]/prices[s][old][0]) for s in syms)/len(syms))
    _,basket=x.r.w.context.market_history(market_days,prices,sector)
    context=x.r.w.context.contexts(basket)
    checks=x.r.m.daily.daily_checks(sorted(basket),prices)
    levels=x.r.m.mark_inputs(sorted(basket),basket,context)
    for d,v in levels.items():
        if not context[d]['周']['full']:
            v['week']=0.
    assert set(days)<=basket.keys()
    return basket,checks,levels


def run():
    hashes=x.b.D.ROUTE.source_files((prior.RUN,x.b.RUN,x.RUN,x.b.D.RESEARCH.P.RUN,x.b.D.CLOCK.AUDIT,x.PH.crash.RUN,x.pressure.GOAL.RUN))
    for p in (Path(__file__),Path(inputs.__file__),Path(prior.__file__),RUN/'hype_extension.json',RUN/'v7_extension.json',
              inputs.SNAP/'state.json',prior.SPOT):
        hashes[p]=x.Z1.digest(p)
    new_state=read_json(inputs.SNAP/'state.json')
    hashes.update({inputs.SNAP/(name+'.json'):item['sha256'] for name,item in new_state['stage_manifest'].items()})
    extended_v7=read_json(RUN/'v7_extension.json')
    hashes.update({x.Z1.REPO/name:sha for name,sha in extended_v7['sources'].items()})
    x.Z1.verify_hashes(hashes)
    src=read_json(prior.RUN/'protocol.json')
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=x.BASE,variants=prior.CASES,capital=src['capital'],
                  costs=src['costs'],windows=dict(crypto=(x.r.FIRST,LAST),portfolio=('2021-10-06',LAST),
                  extension=(x.r.LAST,LAST)),parameters=src['parameters'],execution=src['execution'],
                  scoring='两成本逐日验证旧窗前缀，报告延伸段及全窗。临近末日的新开未满五日单列。',
                  data_visibility=dict(evidence_class='已见历史重建',sources={p.relative_to(x.Z1.REPO).as_posix():h for p,h in hashes.items()}))
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        old=read_json(prior.RUN/'ledger.json')
        snapshot=read_json(x.b.RUN/'ledger.json')
        anchor=read_json(x.b.D.RESEARCH.P.RUN/'anchor_marks.json')['anchors']
        official=read_json(x.RUN/'ledger.json')[x.BASE]
        ctx,plans,prices,tape=targets_and_prices(read_json(RUN/'hype_extension.json'))
        days=x.r.days_between(x.r.FIRST,LAST)
        clocks=x.PH.F.schedule(min(snapshot['clocks']),LAST)
        dates=days,clocks,snapshot['portfolio_start']
        basket,checks,levels=setup_week(prices,days)
        # The source daily engine uses the raw BTC archive for the bar high, including shortened 2017 sessions.
        observe=rebind(prior.signals,SPOT_EXTENSION=inputs.SNAP/'spot.json')
        # BTC OHLC comes from the extended snapshot, whose date labels match the latest parent's UTC20 tape.
        flags=observe(tape,{s:{d:p[0] for d,p in rows.items()} for s,rows in prices.items()})
        make_pair=rebind(x.r.fixed_pair,LAST=LAST)
        results={n:{} for n in (x.BASE,*prior.CASES)}
        ledger={}
        for c,book in snapshot['books'].items():
            parent=plans[c][x.PARENT]
            native=replay(ctx[c],parent,x.BASE)
            raw=anchor[c]|{'crypto_hour':native['hourly']}
            actual_v7=extended_v7['books'][c]
            pair=make_pair(c,raw,sorted(clocks),clocks,actual_v7,prices,raw['v7_existing'])
            cash={f['timestamp']:f['target'] for f in pair['crypto_orders']}
            week=x.b.official.weekly_schedule(days,basket,checks,levels,pair['daily'])
            realized=x.evaluate(native,{'semi':pair['semi']},dates,cash,week,c,raw)
            ledger[c]={}
            original_end=x.r.LAST
            for n,mode in ((x.BASE,None),*prior.CASES.items()):
                caps,events=prior.targets(parent,ctx[c][0]['states'],days,flags,mode or 'pace')
                book_new=realized if mode is None else x.evaluate(replay(ctx[c],prior.apply(parent,caps),n),
                            {'semi':pair['semi']},dates,cash,week,c,raw)
                expected=official[c] if mode is None else old[c][n]
                for k in ('crypto','portfolio'):
                    subset=[a for a in book_new[k] if a['date']<=original_end]
                    if not x.b.matches(subset,expected[k]):
                        disagreement=next(((a,b) for a,b in zip(subset,expected[k])
                            if a['date']!=b['date'] or not isclose(a['equity'],b['equity'],rel_tol=1e-12)),None)
                        raise ValueError(f'{c} {n} {k} 历史前缀不一致 {disagreement}')
                perf={}
                for k,annual in (('crypto',365.),('portfolio',252.)):
                    perf[k]={w:x.scoring.metric(book_new[k],realized[k],annual,left,LAST) for w,left in
                             (('full',book_new[k][0]['date']),('extension',original_end))}
                tail_entries={d:s for d,s in events.items() if d>original_end}
                tail={d:dict(state=s,cap=1. if mode is None else caps[d]) for d,s in tail_entries.items()}
                entry,rows=prior.entry_metrics(events,days,book_new,realized)
                results[n][c]=dict(metrics=perf,entry=entry,new_entries=tail,
                    last_five_truncated=[d for d in tail if days.index(d)+5>=len(days)],
                    new_cap_days={d:v for d,v in caps.items() if d>original_end and v<1.} if mode else {})
                ledger[c][n]=dict(portfolio=book_new['portfolio'],crypto=book_new['crypto'],entries=rows)
                print(c,n,'历史前缀通过，延伸到',LAST,flush=True)
        render(results)
        jm8_v11.write_frozen(RUN/'ledger.json',ledger)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,baseline=x.BASE,results=results,
            protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={f:x.Z1.digest(RUN/f) for f in
                    ('report.md','ledger.json','v7_extension.json','hype_extension.json')}))


def render(results):
    lines=[f'# Z2 底部试仓回测延长 `{ID}@{VERSION}`','',
           '组合与加密覆盖至 2026-12-10。两个成本的正式路径和四个候选均与原窗口逐收盘对账。'
           '新增交易点继续按已完成日线。盘中数据用于按原方案估值、结算和检查成交。','',
           '| 方案 | 成本 | 全窗组合期末差 | 组合最大回撤 | 全窗加密期末差 | 新增区间组合收益 | 新增区间加密收益 | 新底部重开 |',
           '|---|---|---:|---:|---:|---:|---:|---:|']
    for n,by in results.items():
        for c,q in by.items():
            a,b=q['metrics']['portfolio'],q['metrics']['crypto']
            lines.append(f"| {n} | {c} | {a['full']['relative']:+.2%} | {a['full']['drawdown']:.2%} | "
                         f"{b['full']['relative']:+.2%} | {a['extension']['total']:+.2%} | {b['extension']['total']:+.2%} | {len(q['new_entries'])} |")
    lines+=['','区间收益以 2026-11-25 各自收盘为起点，属于已见行情延伸。新增重开日期和未满五日的观察单列在结构化结果。','']
    atomic_write(RUN/'report.md','\n'.join(lines).encode())


if __name__=='__main__':
    run()
