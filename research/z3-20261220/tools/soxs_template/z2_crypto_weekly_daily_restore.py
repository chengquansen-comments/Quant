"""Separate the weekly trim from daily staged restoration in the Z2 crypto sleeve."""

from itertools import product
from math import fsum
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_crypto_weekly_monthly_pulse as monthly
from .backtest_catalog import catalog_lock, read_json

ID,VERSION='z2-crypto-weekly-daily-restore','0.1.0'
w,D,Z1=monthly.w,monthly.w.D,monthly.w.Z1
prior=w.prior
RUN=monthly.RUN.parent/f'{ID}_20261206'
PARENT='z2-crypto-weekpulse-03@0.1.0'
RESERVES=(w.DOSES[0],w.DOSES[1])
TRANCHES={
    'bounce36':((.03,None,.5),(.06,None,1.)),
    'bounce36-ma10':((.03,None,.5),(.06,10,1.)),
    'bounce36-ma20':((.03,None,.5),(.06,20,1.)),
    'bounce246-ma10':((.02,None,1/3),(.04,None,2/3),(.06,10,1.)),
    'bounce15-3-ma10':((.015,None,.5),(.03,10,1.)),
}
CASES={f'z2-crypto-weekdaily-{i:02d}@{VERSION}':dict(reserve=cap,mode=timing)
       for i,(cap,timing) in enumerate(product(RESERVES,TRANCHES),1)}


def daily_checks(days, assets):
    flags={}
    for i,d in enumerate(days):
        if i<20: continue
        use=(prior.BTC,*prior.alt_names(d))
        flags[d]={}
        for span in (10,20):
            crossed={s:assets[s][d][0]>=fsum(assets[s][k][0] for k in days[i-span:i])/span for s in use}
            flags[d][span]=crossed[prior.BTC] and sum(crossed[s] for s in use[1:])>=2
    return flags


def weekly_episodes(days, source, hold):
    positions={d:i for i,d in enumerate(days)}
    current=1.
    deadline=-1
    out={}
    for row in source:
        d=row['date']; i=positions[d]; target=row['target']
        if row['action']=='已持仓且周风险新升':
            if current==1. or i>=deadline:
                deadline=i+hold
            tier=sum(row['weekly']>=x for x in w.BANDS)
            assert tier and i<deadline
            out[d]=(tier,deadline)
        current=target
    return out


def restore_daily(days, market, check, gross, entries, spec):
    mode=TRANCHES[spec['mode']]
    replace={}
    holding=step=0
    lowest=0.
    expires=-1
    former=1.
    logs=[]
    for i,d in enumerate(days):
        value=market[d]; note=None
        if holding and (i>=expires or gross[d]<.05):
            holding=step=0
            note='期限到达或原仓已轻'
        if d in entries:
            holding,expires=entries[d]
            lowest=value; step=0; note='周线档位新升'
        elif holding:
            if value<lowest:
                lowest=value
                if step:
                    step=0
                    note='日线破低，撤销已回补'
            gain=value/lowest-1.
            threshold,gate,_=mode[step]
            if i>=expires-1:
                # Taper the remaining reserve on the last available day.
                keep=min(.5,1.-mode[step-1][2]) if step else .5
                target=1.-spec['reserve'][holding-1]*keep
                if target!=former:
                    replace[d]=target
                    logs.append(dict(date=d,target=target,action='到期前收窄保护',gain=gain))
                former=target
                continue
            if gain>=threshold and (gate is None or check[d][gate]):
                step+=1
                if step==len(mode):
                    holding=step=0
                    note='日线回补完毕'
                else:
                    note='日线分档回补'
        remaining=1.-mode[step-1][2] if step else 1.
        target=1.-spec['reserve'][holding-1]*remaining if holding else 1.
        if target!=former:
            replace[d]=target
            logs.append(dict(date=d,target=target,action=note,gain=value/lowest-1. if lowest else None))
        former=target
    return replace,logs


def render(base, parent, cases, lead, review):
    lines=['# Z2 加密仓周线分档减仓、日线分档回补','',
           '沿用已封存的六日周线短保护首次入险和升档信号。五类回补仅用当日已完成日线和保护内已见低点。'
           '同一日最多恢复一个档，实际成交按下一日线估值。仓位均相对 v1.2.0。','',
           '| 版本 | 成本 | 年化 | 常规终值相对 v1.2.0 | 最大回撤 | ≥10% 次数／天数 | 晚一日相对终值 | 5 日反弹少赚 | 少赚中位 |',
           '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for c,x in base.items():
        q=x['metrics']; lines.append(f"| {w.BASE} | {c} | {q['cagr']:.1%} | — | {q['drawdown']:.2%} | {q['episodes']}／{q['deep_closes']} | — | — | — |")
    for n,e in ({PARENT:parent}|cases).items():
        for c,r in e.items():
            q=r['regular']; b=r['missed']['5']; dist=b['missed_when_worse']
            lines.append(f"| {n} | {c} | {q['cagr']:.1%} | {q['relative']:+.2%} | {q['drawdown']:.2%} | "
                         f"{q['episodes'] }／{q['deep_closes']} | {r['late']['relative']:+.2%} | {b['worse_windows']}／{b['positive_windows']} | "
                         +(f"{dist['median']:.2%}" if dist else '—')+' |')
    lines+=['',f'首选 {lead}。两成本分别移除最大贡献区间后，期末相对 v1.2.0 为 '
                  +'／'.join(f"{review[c]['worst']['relative']:+.2%}" for c in ('main','stress'))+'。',
             '五日反弹以事后谷底作为评分起点，只纳入 v1.2.0 取得正收益的区间。已见历史。','']
    atomic_write(RUN/'report.md','\n'.join(lines).encode())


def run():
    evidence=D.ROUTE.source_files((monthly.RUN,w.RUN,prior.RUN,w.context.RUN))
    for f in (Path(__file__),Path(monthly.__file__),Path(w.__file__)):
        evidence[f]=Z1.digest(f)
    old=read_json(w.RUN/'ledger.json')['baseline']
    paired=read_json(monthly.RUN/'ledger.json')[PARENT]
    parent=read_json(monthly.RUN/'results.json')['candidates'][PARENT]
    days=[r['date'] for r in old['main']['rows']]
    market_days,assets,sector,_=prior.markets(evidence)
    align=daily_checks(market_days,assets)
    _,basket=w.context.market_history(market_days,assets,sector)
    ground={c:{r['date']:(r['equity'],r['gross']) for r in x['rows']} for c,x in old.items()}
    weeks={c:weekly_episodes(days,x['signals'],6) for c,x in paired.items()}
    recorded=read_json(prior.RUN/'events.json')['waves']['山寨篮子']['日 8%']
    reb=w.rebound_windows(days,basket,recorded)
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=w.BASE,comparison_parent=PARENT,variants=CASES,
                  windows=(days[0],days[-1]),capital=dict(reference='v1.2.0 加密净值等起点'),costs=Z1.FEES,
                  parameters=dict(weekly=w.BANDS,expiry=6,restore=TRANCHES,ma='BTC 加至少两币，日线确认'),
                  execution='沿用冻结周档首次进入和升档日期。按已见日线低点反弹，以及邻档均线确认逐步恢复。'
                            '期间再破低重置恢复进度。最迟第六日结束保护，最后一个自然日剩余额度减半。下一固定日线点执行。',
                  scoring='主、压力双成本期末、最大回撤及10%频次与天数，复核下一日线、邻档、逐段和错过的反弹。',
                  data_visibility=dict(evidence_class='已见历史',sources={f.relative_to(Z1.REPO).as_posix():h for f,h in evidence.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(len(CASES),'个周线减仓日线回补版本已冻结',flush=True)
        out,ledgers,stamps={},{},{}
        for n,s in CASES.items():
            out[n],ledgers[n],stamps[n]={},{},{}
            for c,a in ground.items():
                gross={d:v[1] for d,v in a.items()}; bench=old[c]['rows']
                desired,notes=restore_daily(days,basket,align,gross,weeks[c],s)
                shortened,_=restore_daily(days[:-20],basket,align,gross,weeks[c],s)
                assert shortened=={q:v for q,v in desired.items() if q<=days[-21]}
                t=w.schedule(days,desired,1); stamps[n][c]=t
                rows,orders=w.replay(days,a,Z1.FEES[c],t)
                late,late_orders=w.replay(days,a,Z1.FEES[c],w.schedule(days,desired,2))
                out[n][c]=dict(regular=w.metrics(rows,bench),late=w.metrics(late,bench),missed=w.missed(rows,bench,reb))
                ledgers[n][c]=dict(regular=rows,late=late,orders=orders,late_orders=late_orders,signals=notes)
        def score(n):
            x=out[n]; earned=all(q['regular']['relative']>=0. for q in x.values())
            risk=all(q['regular']['drawdown']<old[c]['metrics']['drawdown'] for c,q in x.items())
            return earned and risk,earned,min(q['regular']['relative'] for q in x.values())
        lead=max(CASES,key=score)
        neighbors=[n for n,s in CASES.items() if s['mode']==CASES[lead]['mode'] and n!=lead]
        audits={}
        for n in (lead,*neighbors):
            audits[n]={}
            for c,a in ground.items():
                target=stamps[n][c]; trials=[]
                for start,stop in w.ablation.deviations(target,{}):
                    removed=w.ablation.restore(target,{},start,stop)
                    rows,_=w.replay(days,a,Z1.FEES[c],removed)
                    trials.append(dict(start=start,through=stop,**w.metrics(rows,old[c]['rows'])))
                audits[n][c]=dict(worst=min(trials,key=lambda q:q['relative']),omissions=trials)
        render(old,parent,out,lead,audits[lead])
        jm8_v11.write_frozen(RUN/'ledger.json',ledgers)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,
             candidates=out,lead=lead,neighbors=neighbors,audits=audits,protocol_sha256=Z1.digest(RUN/'protocol.json'),
             artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}))
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
