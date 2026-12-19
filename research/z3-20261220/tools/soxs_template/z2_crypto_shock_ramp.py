"""Replace the Z2 bottom-shock cliff with graduated exposure controls."""
from collections import deque
from itertools import product
from statistics import stdev
import math

import numpy as np

from tools.data_center.storage import atomic_write, canonical
from tools.market import jm8_v11

from . import z2, z1_audit_engine as engine, z2_v11
from . import z2_crypto_bottom_defense as core, z2_crypto_shock_quorum as quorum
from . import z2_crypto_shock_or as hard
from .backtest_catalog import read_json
from .candidate_perp_study import schedule
from .outer_research_study import save

ID='z2-crypto-shock-ramp'
VERSION='0.4.0'
RUN=core.ROOT/'research'/f'{ID}_20261205'
BASE,REGISTERED=core.BASE,z2_v11.CASE
HARD='z2-shock-or-b8-a12@0.3.0'
SYMBOLS=quorum.SYMBOLS
CLOCKS=core.COSTS
GRIDS={
    'abs-fast':(.04,.12,.06,.14),
    'abs-standard':(.06,.14,.08,.16),
    'abs-late':(.08,.16,.10,.18),
    'vol-fast':(.75,2.25,.75,2.25),
    'vol-standard':(1.,2.5,1.,2.5),
    'vol-late':(1.25,3.,1.25,3.),
}
CASES={f'z2-ramp-{name}-cut{cap}@{VERSION}':(name,cap/100)
       for name,cap in product(GRIDS,(50,75,100))}
RECOVERY=.25
REFERENCE=f'z2-ramp-abs-standard-cut75@{VERSION}'


def ramp(x, low, high):
    return min(1.,max(0.,(x-low)/(high-low)))


def causal_vol(moves):
    out={}
    days=sorted(moves)
    for i,d in enumerate(days):
        # Exclude the current shock and its overlap from the trailing scale.
        if i<63:
            continue
        pool=days[i-63:i-3]
        out[d]={s:max(stdev(moves[k][s] for k in pool),1e-6) for s in SYMBOLS}
    return out


def pressure(moves, sigma, profile):
    ll,lh,al,ah=GRIDS[profile]
    out={}
    for d, move in moves.items():
        if profile.startswith('vol') and d not in sigma:
            continue
        n=sigma[d] if profile.startswith('vol') else dict.fromkeys(SYMBOLS,1.)
        scores={s:-move[s]/n[s] for s in SYMBOLS}
        alt=sorted(scores[s] for s in core.ALTS)[1]
        out[d]=max(ramp(scores[core.BTC],ll,lh),ramp(alt,al,ah))
    return out


def overlay(targets, regimes, risk, max_cut, memory=1):
    outcomes={}
    weights={}
    retained=1.
    recent=deque(maxlen=memory)
    for day,row in targets.items():
        active=day>=core.START and regimes[day] in core.BOTTOM and math.fsum(row.values())>0.
        if active:
            if day not in risk:
                raise ValueError(f'缺少已预热风险指标 {day}')
            recent.append(risk[day])
            desired=1.-max_cut*max(recent)
            retained=min(desired,retained+RECOVERY)
        else:
            retained=1.
            recent.clear()
        weights[day]=retained
        outcomes[day]={s:w*retained for s,w in row.items()}
    return outcomes, weights


def static_retention(targets, regimes, factor):
    factor=max(0.,min(1.,factor))
    return {d:{s:x*(factor if regimes[d] in core.BOTTOM else 1.) for s,x in row.items()}
            for d,row in targets.items()}


def match_train_gross(base, adjusted, regimes):
    ds=[d for d in base if d<core.SPLIT and regimes[d] in core.BOTTOM]
    return math.fsum(math.fsum(adjusted[d].values()) for d in ds)/math.fsum(math.fsum(base[d].values()) for d in ds)


def episodes(coef):
    periods=[]
    start=None
    for d,v in coef.items():
        if v<1.-1e-12 and start is None:
            start=d
        if v>=1.-1e-12 and start is not None:
            periods.append((start,d))
            start=None
    return periods+([(start,None)] if start else [])


def run(*,run_dir=RUN,study_id=ID,version=VERSION,cases=CASES,reference=REFERENCE):
    assert ramp(.06,.06,.14)==0. and math.isclose(ramp(.10,.06,.14),.5)
    run_dir.mkdir(parents=True,exist_ok=True)
    def decode(spec):
        idea, cut, *lag = spec
        return idea, cut, lag[0] if lag else 1
    prolonged=any(len(v)==3 for v in cases.values())
    _, original, _=z2_v11.frozen_evidence()
    _, hard_results, _files = hard_evidence()
    protocol=dict(strategy_id=study_id,strategy_version=version,baseline='z2 v1.1.0',
        windows=dict(full=[core.START,core.END],early=[core.START,core.SPLIT],
                     late=[core.SPLIT,core.END],outer=[core.OUTER_START,core.OUTER_END]),
        variants=cases,pressure_ranges=GRIDS,
        data_visibility=dict(asof=core.END,historical='已见历史',method='真实币安标记价格、BTC 现货、实际资金费',
                             hard_candidate_sha256=core.digest(hard.RUN/'results.json'),outer_scope='代理预热诊断'),
        parameters=dict(regimes=sorted(core.BOTTOM),recovery_per_day=RECOVERY,vol_days=60,vol_excluded_overlap=3,
                        reference=reference,freed_cash='KEEP_IN_CRYPTO_SLEEVE'),
        capital=dict(crypto=52000,outer=z2.parent.SEED),costs=dict(fee=.0005,slip={'main':.0005,'stress':.0025},
                                                             outer=z2.parent.FEES),
        execution='同一日线与小时撮合。另测延迟一小时。压力下降时在适用档每天最多恢复原目标的 25%。离开适用档恢复原目标。',
        scoring='不以触发次数做硬筛选。以前段两成本中较小的 Calmar 增量排序。比较后段、参数邻域、训练期匹配平均名义的静态仓位、逐段剔除。')
    if prolonged:
        protocol['parameters']['pressure_memory']='Active bottom days only. Use the rolling maximum, then apply the daily recovery limit.'
    if (run_dir/'protocol.json').exists():
        assert canonical(protocol)==(run_dir/'protocol.json').read_bytes()
    else:
        save(run_dir,'protocol.json',protocol)

    source=jm8_v11.source_tool()
    model,old=source.model,source.old
    hype,bars,_,_,groups=model.prior.fetch_all()
    env=groups[0][0]
    moves=quorum.three_day_changes(env,bars)
    sigma=causal_vol(moves)
    pressure_sets={n:pressure(moves,sigma,n) for n in GRIDS}
    frame,opts=model.prior.input_frames(env,hype)
    start,end=core.utc_stamp(core.START),core.utc_stamp(core.END)
    hours={s:[r for r in rows if start<=r[0]<end] for s,rows in frame.items()}
    replay=old.four_leg_engine()
    baseline=read_json(core.RUN/'daily_targets.json')
    archived=read_json(hard.RUN/'daily_targets.json')
    accounts={}
    risk_domains={}
    paths={}
    weights={}
    events={}
    static={}
    for cfg,c,slip,_ in groups:
        stats={}; paths[c]={};weights[c]={};events[c]={};static[c]={}
        base_targets=baseline[c][BASE]
        controls={BASE:base_targets,REGISTERED:baseline[c][REGISTERED],HARD:archived[c][HARD]}
        windows={BASE:original['crypto'][c][BASE]['windows'],
                 REGISTERED:original['crypto'][c][REGISTERED]['windows'],
                 HARD:hard_results['crypto'][c][HARD]['windows']}
        plans={**controls}
        for name,spec in cases.items():
            key,cut,memory=decode(spec)
            candidate,factors=overlay(base_targets,cfg['states'],pressure_sets[key],cut,memory)
            plans[name]=candidate
            weights[c][name]=factors
            events[c][name]=episodes(factors)
            keep=match_train_gross(base_targets,candidate,cfg['states'])
            label=name.replace('z2-ramp-','z2-ramp-matched-cash-')
            static[c][name]=(label,keep)
            plans[label]=static_retention(base_targets,cfg['states'],keep)
        for name,tx in plans.items():
            book,audit=replay(hours,tx,slip,parent_targets=cfg['parent'],**opts)
            assert book['status']=='complete' and not audit['alerts']
            w=core.score(book['ledger'])
            if name in controls:
                assert w==windows[name]
            stats[name]=dict(windows=w,fees=book['fees'],funding=book['net_funding_paid'],
                              days_reduced=sum(tx[d]!=base_targets[d] for d in base_targets))
            paths[c][name]=book['ledger']
        accounts[c]=stats
        risk_domains[c]=plans
        print(c,'保护、原始对照和风险匹配仓位完成',flush=True)
    def gain(k,w,kind=REGISTERED):
        return min(accounts[c][k]['windows'][w]['calmar']-accounts[c][kind]['windows'][w]['calmar'] for c in CLOCKS)
    order=sorted(cases,key=lambda k:(-gain(k,'early'),k))
    chosen=order[0]
    best_all=max(order,key=lambda k:gain(k,'full'))
    keep_for_test=list(dict.fromkeys([BASE,REGISTERED,HARD,reference,chosen,best_all]))
    matched=[static[CLOCKS[0]][k][0] for k in keep_for_test if k in cases]
    delayed,ablation={},{}

    for cfg,c,slip,_ in groups:
        delayed[c]={};ablation[c]={}
        for name in keep_for_test+matched:
            p=risk_domains[c][name]
            x=engine.crypto(hours,p,start,end,opts,seed=52000,fee=opts['fee'],slip=slip,
                            drift=opts['drift'],maintenance=opts['maintenance'],delay_hours=1)
            assert x['limit_event'] is None
            delayed[c][name]=core.score([dict(date=core.old_day(t),nav=e/52000,gross_leverage=0.)
                                        for t,e,_,_ in x['records']])['full']
        for name in dict.fromkeys([reference,chosen,best_all]):
            trial=[]
            for a,b in events[c][name]:
                q={d:baseline[c][BASE][d] if a<=d<(b or core.END) else row
                   for d,row in risk_domains[c][name].items()}
                book,audit=replay(hours,q,slip,parent_targets=cfg['parent'],**opts)
                assert book['status']=='complete' and not audit['alerts']
                w=core.score(book['ledger'])['full']
                trial.append(dict(start=a,stop=b,calmar=w['calmar'],
                                  delta_registered=w['calmar']-accounts[c][REGISTERED]['windows']['full']['calmar']))
            ablation[c][name]=trial
    # Match Z2's short native scoring window to the two existing hard-protection controls.
    fut, vopt, begin, targets=core.marks_for_outer(env,source,jm8_v11.verify_selection(),hype,bars,groups)
    archive=read_json(z2.parent.MARKS)
    closes={d:t for d,t in archive['closes'].items() if '2025-08-01'<=d<=core.OUTER_END}
    cal=schedule('2025-08-01',core.OUTER_END)
    assert all(cal[d][1]==t for d,t in closes.items())
    outer={}
    boundary=closes[core.OUTER_END]
    market={s:[r for r in series if r[0]<boundary] for s,series in fut.items()}
    flags=core.signals(env,bars)
    for cfg,c,slip,_ in groups:
        out={}
        for name in keep_for_test:
            target=targets[c]
            if name==REGISTERED:
                target,_=core.overlay(target,cfg['states'],flags,core.RULES[REGISTERED])
            elif name==HARD:
                target,_=core.overlay(target,cfg['states'],quorum.patch_flags(flags,moves,hard.VOTES[HARD]),quorum.PROTECTION)
            elif name in cases:
                idea,max_cut,memory=decode(cases[name])
                target,_=overlay(target,cfg['states'],pressure_sets[idea],max_cut,memory)
            book,audit=replay(market,target,slip,parent_targets=cfg['parent'],audit_start=begin,audit_stop=boundary,**vopt)
            assert book['status']=='complete' and not audit['alerts']
            x={r['timestamp']+core.HOUR:r['closing'] for r in audit['audit']}
            days=[d for d,t in sorted(closes.items()) if t in x]
            w=np.array([[x[closes[d]]['nav'],archive['v7'][c][d][0],
                         x[closes[d]]['gross_leverage'],archive['v7'][c][d][1]] for d in days])
            k=days.index(core.OUTER_START)
            book=engine.outer(days,w[:,:2],w[:,2:],z2.parent.RULE,start=k,vol=z2.bounded_weights(w[:,:2],252),
                              seed=z2.parent.SEED,fee_rate=z2.parent.FEES[c],detail=True)
            assert np.allclose(book['leg'].sum(axis=1),book['nav'],rtol=1e-12)
            out[name]=engine.stats(book,days[k:])
            if name in (BASE,REGISTERED,HARD):
                old=(hard_results if name==HARD else original)['outer'][c][name]
                assert all(math.isclose(old[k],out[name][k],rel_tol=1e-10,abs_tol=1e-10) for k in ('total','drawdown','trades'))
        outer[c]=out
        print(c,'组合、执行延迟与剔除对照完成',flush=True)
    stable=[k for k in order if all(gain(k,t)>0 for t in ('full','late'))]
    match_ok=[k for k in order if all(accounts[c][k]['windows'][w]['calmar']>
                    accounts[c][static[c][k][0]]['windows'][w]['calmar'] for c in CLOCKS for w in ('full','late'))]
    for name,v in [('daily_nav',paths),('targets',risk_domains),('retained',weights),('episodes',events),('ablation',ablation)]:
        save(run_dir,name+'.json',v)
    lines=[f'# Z2 底部急跌渐进减仓研究 v{version}','',
           '只在熊市保底与深坑反弹档应用。三日 BTC 跌幅与另类币中第二大的跌幅分别在区间内线性换算，取较高的压力。'
           '跌幅加剧立即按比例减仓，压力缓和后每天最多恢复原目标的 25%。另比较用过去 60 个三日收益率的波动率归一；估计排除当前急跌窗口。',
           '固定曝光对照仅用前段匹配底部档平均名义敞口。全部为已见历史。触发次数用于描述证据，不作为硬筛选门槛。','',
           f'前段首选 {chosen}。全期描述性首位 {best_all}。{len(stable)} 个候选在全期和后段双成本 Calmar 超过登记版。',
           f'{len(match_ok)} 个候选在全期和后段双成本 Calmar 超过自身的固定名义敞口对照。','',
           '| 方案 | 主／压年化 | 主／压回撤 | 主／压最差七日 | 前段 Calmar | 后段 Calmar |',
           '|---|---:|---:|---:|---:|---:|']
    if prolonged:
        lines[3:3]=['','减仓压力取最近数日内的峰值。等压力逐步消退后，每日恢复幅度继续限制。此轮为同窗的迟恢复敏感性检查。','']
    for name in dict.fromkeys([BASE,REGISTERED,HARD,*order,*matched]):
        w=[accounts[c][name]['windows'] for c in CLOCKS]
        fields=['／'.join(f"{x['full'][k]:.2%}" for x in w) for k in ('cagr','drawdown','worst_7d')]
        fields+=['／'.join(f"{x[k]['calmar']:.3f}" for x in w) for k in ('early','late')]
        lines.append('| '+' | '.join((name,*fields))+' |')
    atomic_write(run_dir/'report.md', ('\n'.join(lines)+'\n').encode())
    output=dict(strategy_id=study_id,strategy_version=version,chosen=chosen,descriptive_best=best_all,
                stable_vs_registered=stable,passes_matched=match_ok,matched=static,
                crypto=accounts,outer=outer,ablation=ablation,delay=delayed,protocol_sha256=core.digest(run_dir/'protocol.json'),
                artifacts_sha256={n:core.digest(run_dir/n) for n in
                    ('daily_nav.json','targets.json','retained.json','episodes.json','ablation.json','report.md')})
    save(run_dir,'results.json',output)
    print(run_dir/'results.json',flush=True)


def hard_evidence():
    results=read_json(hard.RUN/'results.json')
    assert core.digest(hard.RUN/'protocol.json')==results['protocol_sha256']
    files=results['artifacts_sha256']
    assert all(core.digest(hard.RUN/p)==h for p,h in files.items())
    return results['protocol_sha256'],results,files


if __name__=='__main__':
    try:
        run()
    except Exception as error:
        save(RUN,'failed_run.json',dict(error=repr(error)))
        raise

