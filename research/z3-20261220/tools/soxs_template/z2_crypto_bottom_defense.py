"""Research bounded de-risking of the JM8 sleeve inside registered Z2."""
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
from itertools import product
from math import log
from pathlib import Path
from statistics import mean, pstdev
import math

import numpy as np

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11
from . import z2, z1_audit_engine as engine
from .backtest_catalog import read_json
from .candidate_perp_study import schedule
from .outer_research_study import save

ROOT = z2.parent.ROOT
RUN = ROOT/'research/z2-crypto-bottom-defense_20261205'
BASE = 'z2-crypto-jm8@1.1.0'
START, SPLIT, END = '2026-02-08', '2026-07-01', '2026-12-03'
OUTER_START, OUTER_END = '2026-08-05', z2.ARCHIVE_STOP
BTC = 'BTCUSDT'
ALTS = ('ETHUSDT','SOLUSDT','HYPEUSDT')
BOTTOM = {'floor','deep'}
COSTS = ('main','stress')
HOUR = 3_600_000
NAMES = {'v7-volume':'放量破位','v7-literal':'放量破位＋原 V7 距前高条件',
         'breadth':'BTC 与至少两币破位','shock':'三日同步急跌'}


@dataclass(frozen=True)
class Rule:
    trigger: str
    keep: float
    days: int
    confirmations: int


RULES = {f"z2-floor-{trigger}-cut{round(100*(1-keep))}-d{days}@0.1.0": Rule(trigger, keep, days, confirms)
         for trigger, keep, (days, confirms) in product(NAMES,(.5,.25,0.),((5,1),(10,2)))}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def utc_stamp(day):
    return int(datetime.fromisoformat(day+'T20:00:00+00:00').timestamp()*1000)


def frozen_inputs():
    active=read_json(z2.ACTIVE)
    assert active['version']=='1.0.0' and active['sha256']==digest(z2.REGISTRATION)
    z=read_json(z2.REGISTRATION)
    for relative,h in z['evidence'].items():
        assert digest(z2.parent.REPO/relative)==h, relative
    b=read_json(z2.RUN/'results.json')
    assert b['protocol_sha256']==digest(z2.RUN/'protocol.json')
    assert all(digest(z2.RUN/n)==h for n,h in b['artifacts_sha256'].items())
    return b,jm8_v11.verify_selection(),jm8_v11.source_tool()


def signals(env, hype_daily):
    data={s:{d:c for d,c,*_ in rows} for s,rows in {**env['daily'],'HYPEUSDT':hype_daily}.items()}
    btc={d.isoformat():(c,q) for d,_,c,_,_,q in env['tape']}
    hi={d:h for d,_,h,*_ in env['bars'][BTC]}
    dates=sorted(d for d in btc if d in hi and all(d in data[s] for s in ALTS))
    close=[btc[d][0] for d in dates]
    quote=[btc[d][1] for d in dates]
    logs=[log(x) for x in close]
    info={}
    for i,d in enumerate(dates[20:],20):
        def z_at(j):
            sample=logs[j-9:j+1]
            spread=pstdev(sample)
            return (logs[j]-mean(sample))/spread if spread else 0.
        z,prev=z_at(i),z_at(i-1)
        average=mean(close[i-9:i+1])
        break_btc=close[i]<min(close[i-5:i]) and close[i]<average and z < -1. and prev-z>=.15
        rvol=quote[i]/mean(quote[i-20:i])
        near=close[i]>=.92*max(hi[k] for k in dates[i-20:i])
        weak=0
        dropping=0
        for prices in data.values():
            trail=[prices[k] for k in dates[i-9:i]]
            now=prices[d]
            weak+=now<min(trail[-5:]) and now<mean([*trail,now])
            dropping+=now/prices[dates[i-3]]<=.90
        info[d]={'v7-volume':break_btc and rvol>=1.30, 'v7-literal':break_btc and rvol>=1.30 and near,
                 'breadth':break_btc and weak>=2, 'shock':close[i]/close[i-3]<=.92 and dropping>=2,
                 'recovery':close[i]>average,'btc_close':close[i], 'relative_volume':rvol,'z10':z,'breaking_alts':weak}
    return info


def overlay(targets, regimes, features, rule):
    out, events = {}, []
    active = None
    confirmations = 0
    previous = False
    for i,(day,row) in enumerate(targets.items()):
        flags = features.get(day,{})
        bottom = day>=START and regimes[day] in BOTTOM
        warning = bottom and sum(row.values())>0. and flags.get(rule.trigger,False)
        if active is not None:
            confirmations=confirmations+1 if flags.get('recovery',False) else 0
            reason=('leave_bottom' if not bottom else 'reclaim_ma10' if confirmations>=rule.confirmations
                    else 'duration' if i-active[0]>=rule.days else None)
            if reason:
                events[-1].update(released=day, release_reason=reason)
                active=None
        if active is None and warning and not previous:
            active=(i,day)
            confirmations=0
            events.append(dict(start=day, regime=regimes[day], gross_before=math.fsum(row.values()),
                               gross_after=math.fsum(row.values())*rule.keep, released=None,
                               btc_close=flags['btc_close'], rvol=flags['relative_volume'],
                               z10=flags['z10'], breaking_alts=flags['breaking_alts']))
        out[day]={s:x*rule.keep for s,x in row.items()} if active else row
        previous=warning
    return out,events


def check_overlay():
    days=['2026-02-09','2026-02-10','2026-02-11','2026-02-12','2026-02-13']
    t={d:{'ETHUSDT':.25} for d in days}
    states={d:'floor' for d in days}
    info={d:{'shock':i==1, 'recovery':i>=2,'btc_close':1.,'relative_volume':1.,'z10':-1.,'breaking_alts':2}
          for i,d in enumerate(days)}
    r=Rule('shock',0.,10,2)
    out, events=overlay(t,states,info,r)
    assert [out[d]['ETHUSDT'] for d in days]==[.25,0.,0.,.25,.25]
    assert len(events)==1 and events[0]['start']==days[1] and events[0]['released']==days[3]
    assert overlay(t,states,dict(list(info.items())[:3]),r)[0][days[2]]==out[days[2]]


def score(ledger):
    out={}
    for key,first,last in (('full',START,END),('early',START,SPLIT),('late',SPLIT,END)):
        rows=[r for r in ledger if first<=r['date']<=last]
        nav=[r['nav'] for r in rows]
        result=engine.nav_stats(nav,[r['date'] for r in rows],[r['gross_leverage'] for r in rows],annual=365.)
        weeks=[b/a-1 for a,b in zip(nav,nav[7:])]
        i=min(range(len(weeks)),key=weeks.__getitem__)
        out[key]=dict(result,worst_7d=weeks[i],worst_7d_since=rows[i]['date'],worst_7d_until=rows[i+7]['date'])
    return out


def window_events(events,book,base):
    nav={r['date']:r['nav'] for r in book['ledger']}
    ref={r['date']:r['nav'] for r in base['ledger']}
    days=list(nav)
    trades={datetime.fromtimestamp(f['timestamp']/1000,timezone.utc).date().isoformat() for f in book['fills']}
    for e in events:
        k=days.index(e['start'])
        e['model_fill_on_start']=e['start'] in trades
        for span in (1,3,7):
            until=days[k+span] if k+span < len(days) else None
            if until:
                a=nav[until]/nav[e['start']]-1
                b=ref[until]/ref[e['start']]-1
                e[f'delta_{span}d']=a-b
                e[f'baseline_return_{span}d']=b


def marks_for_outer(env,source,selected,hype,bars,groups):
    model, common=source.model,source.common
    h=common.own_weights(model.prior.with_floor(env,model.CANDIDATE_PARAMS),bars)[model.ETH][0]
    eth=source.SignalLibrary(env,bars,selected['parameters'],h).make(model.ETH,selected['variants'][jm8_v11.CASE])
    volatility=model.volatility({model.ETH:env['prices'][model.ETH],model.SOL:env['prices'][model.SOL],
                                model.HYPE:{d:c for d,c,*_ in bars}})
    days=sorted(d for d in env['plan'] if d in h and (d,60) in volatility and d<END)
    raw,_=model.schedule(days,volatility,60,'monthly',1/3)
    coeff={d:source.bounds.bounded(w,dict.fromkeys(ALTS,.25),dict.fromkeys(ALTS,.38)) for d,w in raw.items()}
    begin=utc_stamp(days[0]); stop=utc_stamp(END)
    market={s:[b for b in rows if begin<=b[0]<stop] for s,rows in env['hourly'].items()}
    market['HYPEUSDT']=[b for b in hype if begin<=b[0]<stop]
    lookup={x[0]:x for x in market['HYPEUSDT']}
    opts={**env['opts'],'seed':52000.}
    opts['daily_trade_opens']={t:{**row,'HYPEUSDT':lookup[t][1]} for t,row in opts['daily_trade_opens'].items()
                               if begin<=t<stop}
    opts['daily_mark_closes']={t:{**row,'HYPEUSDT':lookup[t-HOUR][5]} for t,row in opts['daily_mark_closes'].items()
                               if begin<t<=stop}
    targets={}
    for cfg,cost,_,raw in groups:
        legs={d:{**cfg['parent'][d],'ETHUSDT':eth.get(d,cfg['parent'][d]['ETHUSDT'])} for d in days}
        targets[cost]=model.allocate(raw,legs,h,coeff,1/3)
    return market,opts,begin,targets


def run():
    RUN.mkdir(parents=True,exist_ok=True)
    official,selection,source=frozen_inputs()
    record=read_json(z2.REGISTRATION)
    protocol=dict(strategy_id='z2-crypto-bottom-defense',strategy_version='0.1.0',baseline='z2@1.0.0',
        crypto_baseline=BASE, variants={k:asdict(r) for k,r in RULES.items()},
        parameters=dict(regimes=sorted(BOTTOM),triggers=NAMES,btc_reference='Binance spot, UTC 20 daily decision',
            price_break='BTC close below past-five lows and SMA10; log-price Z10 < -1 and falls by .15. Breadth additionally needs two of ETH/SOL/HYPE past-five low and below own SMA10.',
            volume='BTC quote volume at least 1.3 times the mean of prior 20; literal adds close at least 92% of past 20 intraday high.',
            shock='3-day BTC loss >=8% and 2 of ETH/SOL/HYPE losses >=10%.',
            recovery='1 close above BTC SMA10 for 5-day rule; 2 closes for 10-day rule; restore at expiry or when leaving bottom. New warning must be a rising edge.',
            locked_exposure='Scale every crypto leg at its frozen target, including BTC if applicable. No freed capital is reassigned to V7.'),
        windows=dict(crypto=[START,END],early=[START,SPLIT],late=[SPLIT,END],outer=[OUTER_START,OUTER_END]),
        data_visibility=dict(at_decision='closed bars only', warmup='crypto uses genuine HYPE. Outer uses the same frozen V7 proxy warmup as registered diagnostic, genuine trade period for scored weeks.',
                             as_of=END, z2_registry_sha256=digest(z2.REGISTRATION), jm8_registry_sha256=digest(jm8_v11.REGISTRATION),
                             paired_sha256=digest(z2.parent.MARKS),code_sha256=digest(Path(__file__))),
        capital=dict(crypto=52000,outer=z2.parent.SEED), costs=dict(fee=.0005,slip={'main':.0005,'stress':.0025},outer=z2.parent.FEES),
        execution='Original hourly perpetual replay uses next hourly open at the completed daily boundary, mark and funding. Stress adds a full hour using separate paired control. These runs model execution and fees, without order-book fill evidence.',
        scoring='Prespecified screen: at least 3 full-sample guard events, main and stress full-period daily drawdown lower by >=1pp, 7-day loss no worse, CAGR loss <=2pp. Late risk and one-hour timing sensitivity reported. All windows are retrospective.')
    if (RUN/'protocol.json').exists():
        assert read_json(RUN/'protocol.json')==protocol
    else:
        save(RUN,'protocol.json',protocol)
    check_overlay()
    model,common,old=source.model,source.common,source.old
    hype,bars,_,_,groups=model.prior.fetch_all()
    env=groups[0][0]
    info=signals(env,bars)
    assert {s for s in BOTTOM} & set(env['states'].values())
    market,opts=model.prior.input_frames(env,hype)
    start,stop=utc_stamp(START),utc_stamp(END)
    hours={s:[b for b in bars if start<=b[0]<stop] for s,bars in market.items()}
    replay=old.four_leg_engine()
    baselines={}
    results,all_events,ledgers,plans={},{},{},{}
    trigger_count={k:sum(f.get(k,False) and env['states'][d] in BOTTOM for d,f in info.items() if START<=d<END) for k in NAMES}
    print('资格区间的触发日',trigger_count,flush=True)
    for cfg,cost,slip,_ in groups:
        archive=read_json(jm8_v11.SOURCE/selection['metrics'][jm8_v11.CASE][cost]['book'])
        baseline=archive['targets']
        actual,aux=replay(hours,baseline,slip,parent_targets=cfg['parent'],**opts)
        assert actual==archive['account'] and not aux['alerts']
        baselines[cost]=actual
        ledgers[cost]={BASE:actual['ledger']}
        all_events[cost]={}
        plans[cost]={BASE:baseline}
        results[cost]={BASE:dict(windows=score(actual['ledger']),fills=len(actual['fills']),funding=actual['net_funding_paid'],
                                 turnover=actual['traded_notional'],fees=actual['fees'])}
        def delay(target):
            delayed=engine.crypto(hours,target,start,stop,opts,seed=52000,fee=opts['fee'],slip=slip,
                                  drift=opts['drift'],maintenance=opts['maintenance'],delay_hours=1)
            assert delayed['limit_event'] is None
            return {**score([dict(date=old_day(t),nav=equity/52000,gross_leverage=0.)
                             for t,equity,_,_ in delayed['records']])['full'],'fills':len(delayed['fills'])}
        results[cost][BASE]['delay_1h']=delay(baseline)
        for label,rule in RULES.items():
            changed,events=overlay(baseline,env['states'],info,rule)
            assert all(0.<=w<=baseline[d][s] for d,row in changed.items() for s,w in row.items())
            prefix={d:r for d,r in baseline.items() if d<SPLIT}
            partial,partial_events=overlay(prefix,env['states'],info,rule)
            assert partial=={d:r for d,r in changed.items() if d<SPLIT}
            if changed==baseline:
                book=actual
            else:
                book,aux=replay(hours,changed,slip,parent_targets=cfg['parent'],**opts)
                assert book['status']=='complete' and not aux['alerts']
            window_events(events,book,actual)
            windows=score(book['ledger'])
            results[cost][label]=dict(windows=windows,events=len(events),days_cut=sum(changed[d]!=row for d,row in baseline.items()),
                           fills=len(book['fills']),funding=book['net_funding_paid'],fees=book['fees'],turnover=book['traded_notional'],
                           delay_1h=results[cost][BASE]['delay_1h'] if changed==baseline else delay(changed))
            ledgers[cost][label]=book['ledger']
            all_events[cost][label]=events
            plans[cost][label]=changed
        print(cost,'冻结四腿基线逐笔复现，全部候选和延迟跑完',flush=True)
    # Proxy-warmed Z2 comparison uses the same marked period as the archived portfolio.
    outer_hours,outer_opts,begin,outer_targets=marks_for_outer(env,source,selection,hype,bars,groups)
    p=read_json(z2.parent.MARKS)
    cal=schedule('2025-08-01',OUTER_END)
    closes={d:t for d,t in p['closes'].items() if d in cal}
    assert all(cal[d][1]==t for d,t in closes.items())
    paired={}
    for cfg,cost,slip,_ in groups:
        paired[cost]={}
        outer_stop=closes[OUTER_END]
        rows={s:[b for b in bars if b[0]<outer_stop] for s,bars in outer_hours.items()}
        target=outer_targets[cost]
        def outer(trade):
            book,trace=replay(rows,trade,slip,parent_targets=cfg['parent'],audit_start=begin,audit_stop=outer_stop,**outer_opts)
            assert book['status']=='complete' and not trace['alerts']
            marks={x['timestamp']+HOUR:x['closing'] for x in trace['audit']}
            ds=sorted(d for d,t in closes.items() if t in marks)
            data=np.array([(marks[closes[d]]['nav'],p['v7'][cost][d][0],marks[closes[d]]['gross_leverage'],
                            p['v7'][cost][d][1]) for d in ds])
            px, gross=data[:,:2],data[:,2:]
            first=ds.index(OUTER_START)
            assert first>=253
            sim=engine.outer(ds,px,gross,z2.parent.RULE,start=first,vol=z2.bounded_weights(px,252),
                             seed=z2.parent.SEED,fee_rate=z2.parent.FEES[cost],detail=True)
            assert np.allclose(sim['leg'].sum(axis=1),sim['nav'],rtol=1e-12)
            return engine.stats(sim,ds[first:])
        base=outer(target)
        archived=official['metrics'][cost]['z2']
        for k in ('total','drawdown','trades'):
            assert math.isclose(base[k],archived[k],rel_tol=1e-10,abs_tol=1e-10), (cost,k,base[k],archived[k])
        paired[cost][BASE]=base
        for label,rule in RULES.items():
            changed,_=overlay(target,env['states'],info,rule)
            paired[cost][label]=base if changed==target else outer(changed)
        print(cost,'Z2 代理预热、原生评分对照复现',flush=True)
    save(RUN,'daily_ledgers.json',ledgers)
    save(RUN,'daily_targets.json',plans)
    save(RUN,'guard_events.json',all_events)
    summarize(results,paired,all_events,trigger_count,env,plans)
    return RUN/'results.json'


def old_day(t):
    return datetime.fromtimestamp(t/1000,timezone.utc).date().isoformat()


def summarize(metrics,outer,events,triggers,env,plans):
    base={c:metrics[c][BASE]['windows']['full'] for c in COSTS}
    passed=[]
    for k in RULES:
        if all(metrics[c][k]['events']>=3 and metrics[c][k]['windows']['full']['drawdown']<=base[c]['drawdown']-.01
               and metrics[c][k]['windows']['full']['worst_7d']>=base[c]['worst_7d']
               and metrics[c][k]['windows']['full']['cagr']>=base[c]['cagr']-.02 for c in COSTS):
            passed.append(k)
    score_window=lambda d,k:d[k]
    def ranking(k):
        return min(metrics[c][k]['windows']['early']['calmar']-metrics[c][BASE]['windows']['early']['calmar']
                   for c in COSTS)
    order=sorted(RULES,key=ranking,reverse=True)
    regimes=Counter(env['states'][d] for d,row in plans['main'][BASE].items() if sum(row.values())>0.)
    result=dict(strategy_id='z2-crypto-bottom-defense',strategy_version='0.1.0',protocol_sha256=digest(RUN/'protocol.json'),
                screening_pass=passed, early_rank=order, crypto=metrics, outer=outer, warning_days=triggers,
                positive_baseline_regime_days=regimes, outer_scope='代理预热诊断，Z2 原生 252 日预热尚未满足',
                artifacts_sha256={name:digest(RUN/name) for name in ('daily_ledgers.json','daily_targets.json','guard_events.json')})
    lines=['# Z2 加密底部破位保护研究 v0.1.0','',
           '基准为 Z2 v1.0.0 的加密子仓 JM8 v1.1.0。只在熊市保底与深坑反弹档启动保护，保留 50%、25% 或清仓。'
           '退出档位、确认收复 BTC 10 日均线或到期后恢复原策略。母版四腿账本逐笔复现。','',
           '加密评分期 2026-02-08 至 2026-12-03，分段切点 07-01，日期按 UTC 20:00。'
           '组合在 2026-08-05 至 11-18 评分，沿用原 Z2 的代理预热诊断。严格原生 252 日预热尚无足够样本。','',
           f'预设筛选通过数 {len(passed)}／{len(RULES)}。已见历史，按前段双成本 Calmar 增幅排序；未用后段重选。','',
           '| 版本 | 触发次数 主／压力 | CAGR 主／压力 | 最大回撤 主／压力 | 最差7日 主／压力 | 延迟1小时回撤 主／压力 | Z2 回撤 主／压力 |',
           '|---|---:|---:|---:|---:|---:|---:|']
    def fmt(rows, key, precision='.2%'):
        return '／'.join(format(row.get(key,0),precision) for row in rows)
    for k in [BASE,*order]:
        rows=[metrics[c][k] for c in COSTS]; m=[row['windows']['full'] for row in rows]
        lines.append('| '+' | '.join((k,fmt(rows,'events','d'),fmt(m,'cagr'),fmt(m,'drawdown'),fmt(m,'worst_7d'),
                  fmt([row['delay_1h'] for row in rows],'drawdown'),fmt([outer[c][k] for c in COSTS],'drawdown')))+' |')
    lines+=['','币安真实合约标记与资金费回放使用冻结输入。风险动作以决策后的小时开盘模拟，Maker 挂单成交能力独立待验证。',
            '逐日净值、目标和每次减仓后的 1／3／7 日相对损益保存在同目录。']
    atomic_write(RUN/'report.md', ('\n'.join(lines)+'\n').encode())
    result['artifacts_sha256']['report.md']=digest(RUN/'report.md')
    save(RUN,'results.json',result)

if __name__=='__main__':
    try:
        print(run(),flush=True)
    except Exception as e:
        save(RUN,'failed_run.json',dict(error=type(e).__name__,detail=str(e)))
        raise

