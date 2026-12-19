"""Test short capacity windows on the weekly-risk and monthly-restoration model."""

from itertools import product
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_crypto_weekly_monthly_reserve as w
from .backtest_catalog import catalog_lock, read_json

ID,VERSION='z2-crypto-weekly-monthly-pulse','0.1.0'
RUN=w.RUN.parent/f'{ID}_20261206'
DOSES,HOLDS,MODES=w.DOSES[:2],(3,6),('band','acceleration')
CASES={f'z2-crypto-weekpulse-{i:02d}@{VERSION}':dict(dose=a,hold=b,mode=c)
       for i,(a,b,c) in enumerate(product(DOSES,HOLDS,MODES),1)}


def pulse(days, basket, levels, facts, book, spec):
    reserve=band_before=stage=0
    expires=-1
    bottom=0.
    recently_accelerated=False
    former=1.
    order,events={},[]
    for i,d in enumerate(days):
        x=levels[d]; dd=x['周']['drawdown']; band=sum(dd>=a for a in w.BANDS)
        accelerated=(i>=3 and dd>=.10 and dd-levels[days[i-3]]['周']['drawdown']>=.04)
        new=band>band_before or (spec['mode']=='acceleration' and accelerated and not recently_accelerated)
        f=facts[d]
        confirmed=not f['btc_under20'] and f['alt_over20']>=2
        month=sum(x['月']['drawdown']>=k for k in (.15,.30)); first,needs_ma,full=w.RECOVERY['monthly'][month]
        value=basket[d]; base_gross=book[d]['gross']; explanation=None
        if reserve and (i>=expires or base_gross<.05):
            reserve=stage=0
            explanation='期限到达或原仓已轻'
        if new and band and base_gross>=.50 and (not reserve or (band>reserve and i<expires-1)):
            expires=i+spec['hold'] if not reserve else expires
            reserve, stage, bottom=band,0,value
            explanation='已持仓且周风险新升'
        elif reserve:
            bottom=min(bottom,value)
            gain=value/bottom-1.
            if not stage and (i>=expires-1 or (gain>=first and (confirmed or not needs_ma))):
                stage=1
                explanation='回补一半'
            elif stage and gain>=full and confirmed:
                reserve=stage=0
                explanation='回补完毕'
        target=1.-spec['dose'][reserve-1]*(.5 if stage else 1.) if reserve else 1.
        if target!=former:
            order[d]=target
            events.append(dict(date=d,target=target,action=explanation,weekly=dd,monthly=x['月']['drawdown'],base_gross=base_gross))
        band_before,recently_accelerated,former=band,accelerated,target
    return order,events


def run():
    prior=w.prior; D=w.D; Z1=w.Z1
    hashes=D.ROUTE.source_files((w.RUN,prior.RUN,w.context.RUN))
    for f in (Path(__file__),Path(w.__file__)):
        hashes[f]=Z1.digest(f)
    old=read_json(w.RUN/'ledger.json')['baseline']
    days=[r['date'] for r in old['main']['rows']]
    md,assets,sector,regimes=prior.markets(hashes)
    _,basket=w.context.market_history(md,assets,sector)
    levels=w.context.contexts(basket); facts=prior.observations(md,assets,regimes)
    waves=read_json(prior.RUN/'events.json')['waves']['山寨篮子']['日 8%']
    reb=w.rebound_windows(days,basket,waves)
    inputs={c:{r['date']:(r['equity'],r['gross']) for r in x['rows']} for c,x in old.items()}
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=w.BASE,variants=CASES,
        windows=(days[0],days[-1]),capital=dict(parent='v1.2.0 同一参考净值起算'),costs=Z1.FEES,
        parameters=dict(weekly=w.BANDS,acceleration=.04,look=3,minimum_gross=.50,flat_gross=.05,month=w.RECOVERY['monthly']),
        execution='周级风险升级或三日累计回撤扩大四个百分点时，仅对已有名义敞口的子仓暂留现金。'
                  '月级回撤决定提前分批恢复。保护有三日或六日到期，最后一根信号减半。原仓极轻时结束新层。'
                  '下一根UTC20固定日线执行；单独核对再晚一日。',
        scoring='双成本收益、最大回撤、10%频次与日数、谷底反弹、邻档与关键段撤销。',
        data_visibility=dict(evidence_class='已见历史',sources={p.relative_to(Z1.REPO).as_posix():h for p,h in hashes.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(len(CASES),'个加密周月短保护版本已冻结',flush=True)
        results,ledgers,targets={},{},{}
        for n,s in CASES.items():
            results[n],ledgers[n],targets[n]={},{},{}
            for c,mark in inputs.items():
                previous=old[c]['rows']; book={r['date']:r for r in previous}
                obs,notes=pulse(days,basket,levels,facts,book,s)
                prefix,_=pulse(days[:-20],basket,levels,facts,book,s)
                assert prefix=={k:v for k,v in obs.items() if k<=days[-21]}
                t=w.schedule(days,obs,1); targets[n][c]=t
                rows,orders=w.replay(days,mark,Z1.FEES[c],t)
                late,late_orders=w.replay(days,mark,Z1.FEES[c],w.schedule(days,obs,2))
                results[n][c]=dict(regular=w.metrics(rows,previous),late=w.metrics(late,previous),missed=w.missed(rows,previous,reb))
                ledgers[n][c]=dict(regular=rows,late=late,orders=orders,late_orders=late_orders,signals=notes)
        def score(n):
            group=results[n]
            earned=all(v['regular']['relative']>=0. for v in group.values())
            mdd=all(v['regular']['drawdown']<old[c]['metrics']['drawdown'] for c,v in group.items())
            return earned and mdd,earned,min(v['regular']['relative'] for v in group.values())
        lead=max(CASES,key=score); nearby=[n for n,s in CASES.items() if sum(v!=s[k] for k,v in CASES[lead].items())==1]
        robustness={}
        for n in (lead,*nearby):
            robustness[n]={}
            for c,mark in inputs.items():
                t=targets[n][c]; trials=[]
                for start,stop in w.ablation.deviations(t,{}):
                    adjusted=w.ablation.restore(t,{},start,stop)
                    rows,_=w.replay(days,mark,Z1.FEES[c],adjusted)
                    trials.append(dict(start=start,through=stop,**w.metrics(rows,old[c]['rows'])))
                assert trials
                robustness[n][c]=dict(worst=min(trials,key=lambda z:z['relative']),omissions=trials)
        lines=['# Z2 加密仓周月分档的短保护','',
               '只有周风险新升且原仓仍有名义敞口才启动；月跌幅决定提前回补时点。三或六日到期，最后一日减半。','',
               '| 版本 | 成本 | 年化 | 终值相比 v1.2.0 | 最大回撤 | ≥10% 次数／日数 | 晚一日相对终值 | 五日反弹少赚次数／样本 |',
               '|---|---|---:|---:|---:|---:|---:|---:|']
        for n,x in results.items():
            for c,v in x.items():
                q=v['regular']; t=v['missed']['5']
                lines.append(f"| {n} | {c} | {q['cagr']:.1%} | {q['relative']:+.2%} | {q['drawdown']:.2%} | "
                             f"{q['episodes']}／{q['deep_closes']} | {v['late']['relative']:+.2%} | {t['worse_windows']}／{t['positive_windows']} |")
        lines+=['',f"首选 {lead}。撤销最大贡献阶段后，两档终值相对 v1.2.0 为 "
                 +'／'.join(f"{robustness[lead][c]['worst']['relative']:+.2%}" for c in ('main','stress'))+'。已见历史。','']
        atomic_write(RUN/'report.md','\n'.join(lines).encode())
        jm8_v11.write_frozen(RUN/'ledger.json',ledgers)
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,candidates=results,
           lead=lead,neighbors=nearby,robustness=robustness,protocol_sha256=Z1.digest(RUN/'protocol.json'),
           artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}))
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
