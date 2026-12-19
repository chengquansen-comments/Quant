"""Backtest weekly risk tiers and monthly rebound restoration on the Z2 crypto sleeve."""

from itertools import product
from math import isclose
from pathlib import Path

from tools.data_center.storage import atomic_write
from tools.market import jm8_v11

from . import z2_crypto_higher_timeframe_context as context
from . import z2_v7_daily_pressure as ablation
from .backtest_catalog import catalog_lock, read_json
from .z2_two_phase_drawdown import profile

ID,VERSION='z2-crypto-weekly-monthly-reserve','0.1.0'
prior=context.prior
D,Z1,CLOCK,PH=prior.d,prior.Z1,prior.CLOCK,prior.PH
RUN=prior.RUN.parent/f'{ID}_20261206'
BASE='z2@1.2.0'
BANDS=(.10,.20,.30)
DOSES=((.025,.05,.10),(.05,.125,.25),(.10,.25,.40))
RECOVERY={
    'uniform':((.03,False,.06),)*3,
    'monthly':((.03,False,.06),(.06,False,.08),(.06,True,.10)),
    'confirmed':((.03,True,.06),(.06,True,.10),(.08,True,.12)),
}
CASES={f'z2-crypto-weekmonth-{i:02d}@{VERSION}':dict(reserve=res,recovery=mode)
       for i,(res,mode) in enumerate(product(DOSES,RECOVERY),1)}


def plans(days, close, levels, facts, spec):
    held=prior_band=stage=0
    low=None
    old=1.
    signals,log={},[]
    for day in days:
        weekly=levels[day]['周']['drawdown']; monthly=levels[day]['月']['drawdown']
        band=sum(weekly>=x for x in BANDS)
        amount=close[day]
        month=sum(monthly>=x for x in (.15,.30))
        f=facts[day]; confirmed=not f['btc_under20'] and f['alt_over20']>=2
        new_low=low is not None and amount<low
        change=None
        if band and (band>prior_band or (new_low and held and stage) or (new_low and not held)):
            held,stage=band,0
            low=amount
            change='减仓或重新保护'
        elif held:
            low=min(low,amount)
            gain=amount/low-1.
            first,needs_ma,full=RECOVERY[spec['recovery']][month]
            if stage==0 and gain>=first and (confirmed or not needs_ma):
                stage=1
                change='回补一半'
            elif stage==1 and gain>=full and confirmed:
                held=stage=0
                change='回补完毕'
        elif not band:
            low=None
        desired=1.-spec['reserve'][held-1]*(1. if stage==0 else .5) if held else 1.
        if desired!=old:
            signals[day]=desired
            log.append(dict(date=day,target=desired,action=change,week_drawdown=weekly,month_drawdown=monthly,
                            rebound=None if low is None else amount/low-1.,ma_reclaimed=confirmed))
        prior_band,old=band,desired
    return signals,log


def schedule(days, obs, delay):
    ix={d:i for i,d in enumerate(days)}
    assert delay>=1
    return {PH.CORE.utc_stamp(days[ix[d]+delay]):w for d,w in obs.items() if ix[d]+delay<len(days)}


def replay(days, source, fees, times):
    closing={PH.CORE.utc_stamp(day):day for day in days}
    pre={t:source[day] for t,day in closing.items()}
    curve,fills=CLOCK.overlay(pre,times,closing,fees)
    rows=[dict(date=day,equity=curve[day][0],gross=curve[day][1]) for day in days]
    assert all(r['equity']>0 for r in rows)
    return rows,fills


def metrics(rows, v12):
    days=[r['date'] for r in rows]; nav=[r['equity'] for r in rows]
    core=PH.F.engine.nav_stats(nav,days,annual=365.,gross=[r['gross'] for r in rows])
    risk=profile(rows,CLOCK.SEAM)
    i=days.index(CLOCK.SEAM)
    splits={}
    for n,lo,hi in (('无 HYPE',0,i+1),('含 HYPE',i,len(days))):
        final=nav[hi-1]/nav[lo]
        cmp=v12[hi-1]['equity']/v12[lo]['equity']
        x=PH.F.engine.nav_stats(nav[lo:hi],days[lo:hi],annual=365.)
        base=PH.F.engine.nav_stats([z['equity'] for z in v12[lo:hi]],days[lo:hi],annual=365.)
        splits[n]=dict(relative=final/cmp-1.,drawdown=x['drawdown'],baseline_drawdown=base['drawdown'])
    return dict(core,relative=rows[-1]['equity']/v12[-1]['equity']-1.,splits=splits,
                episodes=risk['counts']['0.1'],deep_closes=risk['closes_at_10'])


def rebound_windows(days, close, existing):
    ix={d:i for i,d in enumerate(days)}
    windows={5:[],10:[]}
    for event in existing:
        trough=event['trough']
        if not event['turn'] or trough not in ix:
            continue
        for n,group in windows.items():
            if ix[trough]+n<len(days):
                after=days[ix[trough]+n]
                group.append(dict(start=trough,end=after,market_gain=close[after]/close[trough]-1.))
    return windows


def missed(rows,v12,windows):
    actual={r['date']:r['equity'] for r in rows}; old={r['date']:r['equity'] for r in v12}
    output={}
    for n,records in windows.items():
        found=[]
        for w in records:
            a,b=w['start'],w['end']; prior_gain=old[b]/old[a]-1.
            if prior_gain<=0.: continue
            current=actual[b]/actual[a]-1.
            found.append(dict(w,baseline_gain=prior_gain,candidate_gain=current,delta=current-prior_gain))
        loses=[e for e in found if e['delta']<-1e-12]
        output[str(n)]=dict(positive_windows=len(found),worse_windows=len(loses),
            median_delta=prior.stats.distribution(x['delta'] for x in found),
            missed_when_worse=prior.stats.distribution(-x['delta'] for x in loses),
            worst=min(found,key=lambda e:e['delta']) if found else None,events=found)
    return output


def render(baseline,results,lead,robust):
    lines=['# Z2 加密仓周线分档减仓与月线分批回补','',
           '以 v1.2.0 同成本加密子仓为对照。在参考净值叠加新的现金保护，资金随子仓复利。'
           '13 个完成周的最高收盘为减仓锚，12 个完成月的最高收盘为回补锚，日线确认后下一根日线执行。','',
           '| 版本 | 成本 | 年化 | 期末相对 v1.2.0 | 最大回撤 | ≥10% 回撤次数／收盘 | 晚一日的相对终值 | 五日反弹变差次数 | 变差时少赚中位 |',
           '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for c,r in baseline.items():
        lines.append(f"| {BASE} | {c} | {r['cagr']:.1%} | — | {r['drawdown']:.2%} | {r['episodes']}／{r['deep_closes']} | — | — | — |")
    for n,group in results.items():
        for c,q in group.items():
            a=q['regular']; m=q['missed']['5']; w=m['missed_when_worse']
            lines.append(f"| {n} | {c} | {a['cagr']:.1%} | {a['relative']:+.2%} | {a['drawdown']:.2%} | {a['episodes']}／{a['deep_closes']} | "
                         f"{q['late']['relative']:+.2%} | {m['worse_windows']}／{m['positive_windows']} | "+(f"{w['median']:.2%}" if w else '—')+' |')
    lines+=['','反弹窗口从独立山寨下跌事件的事后谷底开始，分别记录 5 日、10 日。只统计这段中 v1.2.0 正收益的窗口。'
                 '事后谷底参与评估，交易信号仅追踪截至当日的低点。错过反弹的差额为两端净值涨幅之差。', '',
            f'## 首选 {lead} 的复核','',
            '| 成本 | 无 HYPE 期相对终值 | 含 HYPE 期相对终值 | 撤销最大贡献阶段后相对终值 | 最大贡献阶段数量 |',
            '|---|---:|---:|---:|---:|']
    for c,r in robust.items():
        x=results[lead][c]['regular']['splits']
        lines.append(f"| {c} | {x['无 HYPE']['relative']:+.2%} | {x['含 HYPE']['relative']:+.2%} | "
                     f"{r['worst']['relative']:+.2%} | {len(r['omissions'])} |")
    lines+=['','选版优先双成本均保住期末净值并改善最大回撤，其次双成本均保住期末净值，再按较差一侧相对终值排序。'
            '仅为加密子仓已见历史回放。','']
    atomic_write(RUN/'report.md','\n'.join(lines).encode())


def run():
    evidence=D.ROUTE.source_files((prior.RUN,context.RUN,D.RUN,prior.selected.study.RUN,PH.crash.RUN))
    for x in (Path(__file__),Path(context.__file__),Path(prior.__file__),prior.selected.REGISTRATION):
        evidence[x]=Z1.digest(x)
    current=read_json(prior.selected.z2.SERIES_ACTIVE)
    assert current['version']=='1.2.0' and current['sha256']==evidence[prior.selected.REGISTRATION]
    source,_,clocks,marks,checked=D.RESEARCH.P.anchors_from_sources(); evidence.update(checked)
    market_days,assets,sector,states=prior.markets(evidence)
    _,basket=context.market_history(market_days,assets,sector)
    levels=context.contexts(basket); facts=prior.observations(market_days,assets,states)
    days=[d for d in market_days if prior.START<=d<=prior.SCORED_END]
    assert all(levels[t]['周']['full'] and levels[t]['月']['full'] for t in days)
    old=read_json(prior.selected.study.RUN/'ledger.json')[prior.selected.CASE]
    recorded=read_json(prior.RUN/'events.json')['waves']['山寨篮子']['日 8%']
    fee_note=dict(supplementary_one_way_nominal=Z1.FEES,underlying='v1.2.0 原交易费用、资金费和迁仓已含于参考净值')
    protocol=dict(strategy_id=ID,strategy_version=VERSION,baseline=BASE,variants=CASES,windows=(days[0],days[-1]),
                  capital=source['seed'],costs=fee_note,
                  parameters=dict(weekly=BANDS,month=(.15,.30),recovery=RECOVERY,majors=(13,12),cutover=CLOCK.SEAM),
                  execution='在 v1.2.0 参考子仓上按比例暂留现金，触发只用已完成 UTC20 日线。'
                  '周级分档升级或恢复后破保护低点时重新减仓；余额先回一半，再按原始 SMA20 和反弹条件回足。'
                  '同一日只前进一步，下一根日线估值执行，延迟一日另行核查。',
                  scoring='两成本收益及最大回撤、10%次数和日数、三腿与四腿、从事后谷底开始的5及10日反弹损失、参数邻档和逐段撤销。',
                  data_visibility=dict(evidence_class='已见历史',sources={f.relative_to(Z1.REPO).as_posix():h for f,h in evidence.items()}))
    RUN.mkdir(parents=True,exist_ok=True)
    with catalog_lock(RUN):
        jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        print(len(CASES),'个周线减仓、月线回补版本已冻结',flush=True)
        inputs={c:prior.sleeve(market_days,clocks,a,old[c],c) for c,a in marks.items()}
        baseline={}
        for c,mark in inputs.items():
            rows,orders=replay(days,mark,Z1.FEES[c],{})
            assert not orders and all(isclose(r['equity'],mark[r['date']][0],rel_tol=1e-12) for r in rows)
            baseline[c]=dict(rows=rows,metrics=metrics(rows,rows))
        reb=rebound_windows(days,basket,recorded)
        results,ledgers,targets={},{},{}
        for n,s in CASES.items():
            obs,notes=plans(days,basket,levels,facts,s)
            shortened,_=plans(days[:-25],basket,levels,facts,s)
            assert shortened=={q:w for q,w in obs.items() if q<=days[-26]}
            ref=schedule(days,obs,1); late=schedule(days,obs,2)
            targets[n]=ref; results[n],ledgers[n]={},{}
            for c,mark in inputs.items():
                v=baseline[c]['rows']; rows,orders=replay(days,mark,Z1.FEES[c],ref)
                later,late_orders=replay(days,mark,Z1.FEES[c],late)
                results[n][c]=dict(regular=metrics(rows,v),late=metrics(later,v),missed=missed(rows,v,reb))
                ledgers[n][c]=dict(regular=rows,late=later,orders=orders,late_orders=late_orders,signals=notes)
        def score(n):
            g=results[n]; earned=all(x['regular']['relative']>=0. for x in g.values())
            mdd=all(x['regular']['drawdown']<baseline[c]['metrics']['drawdown'] for c,x in g.items())
            return earned and mdd,earned,min(v['regular']['relative'] for v in g.values())
        lead=max(CASES,key=score); spec=CASES[lead]; checked={}
        neighbors=[n for n,s in CASES.items() if s['recovery']==spec['recovery'] and
                   abs(DOSES.index(s['reserve'])-DOSES.index(spec['reserve']))==1]
        for n in (lead,*neighbors):
            checked[n]={}
            for c,mark in inputs.items():
                tests=[]
                for start,stop in ablation.deviations(targets[n],{}):
                    alt=ablation.restore(targets[n],{},start,stop)
                    rows,_=replay(days,mark,Z1.FEES[c],alt)
                    tests.append(dict(start=start,through=stop,**metrics(rows,baseline[c]['rows'])))
                assert tests
                checked[n][c]=dict(worst=min(tests,key=lambda x:x['relative']),omissions=tests)
        control={c:r['metrics'] for c,r in baseline.items()}
        jm8_v11.write_frozen(RUN/'ledger.json',dict(baseline=baseline,variants=ledgers))
        render(control,results,lead,checked[lead])
        jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=ID,strategy_version=VERSION,baseline=control,
            candidates=results,lead=lead,near=neighbors,robustness=checked,protocol_sha256=Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={n:Z1.digest(RUN/n) for n in ('report.md','ledger.json')}))
    print(RUN/'report.md',flush=True)


if __name__=='__main__':
    run()
