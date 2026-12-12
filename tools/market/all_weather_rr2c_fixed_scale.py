"""RR-2C post-screen two-dose counterfactual using fixed research targets."""
from argparse import ArgumentParser
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market import all_weather_rr2c as research
from tools.market.all_weather_dest1_analysis import PERIODS, STRESS, slices
from tools.market.all_weather_stage1r import js, sha, years
from tools.market.all_weather_v21.metrics import match_scales, returns, risk_metrics


SOURCES=('J-TREND','J-MV','RB40')
SCALES=(.95,.90)


def route(source,scale):
    return f'S{round(100*scale)}-{source}'


def freeze(out,prior):
    spec=dict(version='AW-RR-2C-FIXED-SCALE@1.0.0',classification='Post-screen seen-history diagnostic. '
              'Designed after the 19 L1 results. No independent confirmation or change to L1 selection.',
        versions=[route(k,v)+'@1.0.0' for v in SCALES for k in SOURCES],
        source_targets={k:sha(prior/'paths'/(k+'-targets.csv')) for k in SOURCES},
        preexisting_inputs='Use frozen L1 source monthly final targets, undo the contemporaneous DBC half '
                           'to recover its pre-guard opening target, multiply all noncash capital targets by dose, '
                           'and replay the same DBC daily overlay, fills and cash carry. No new timing signal.',
        constraints='Check max(55%,RB40 current normalized noncash equity Euler share) at every month-end '
                    'post-guard target. If the scaled target exceeds it, try unchanged source, then RB40. '
                    'Keep and disclose fallback months. Equation tolerance 2e-9 of risk share. Original capital caps.',
        costs=[5,10,20],modes=list(research.dr.MODES),population='same completed 4654 sessions',
        evaluation='Full sample and three fixed segments under all costs and both delay clocks. '
                   'Use consistent cost/clock reference in each comparison; raw and pairwise equal realized risk.',
        bootstrap=dict(pairs='each path against A0 and B; each non-RB40 vs same-dose RB40; '
                             'J-TREND vs same-dose J-MV; each vs own unscaled source.',
                       block=63,draws=10000,seed=20261275,selection_family=25,
                       definition='Synchronized circular moving daily-return blocks at 10bp regular. '
                                  'Report nominal and selection-adjusted 95% intervals for each contrast; '
                                  'fixed pairwise BIL-only scaling coefficients in equal-risk resamples. '
                                  'Multiplicity across doses plus L1 selection remains exploratory.'),
        evidence='Highest positive year and frozen stress event removed separately from historical paired '
                 'log contribution, with surviving direction. No new trading simulation on deleted windows.')
    path=out/'protocol.json'
    if path.exists():
        assert json.loads(path.read_text('utf8'))==spec
    else:
        js(path,spec)
    return spec


def construct(out,prior,m,books,features,guard):
    audits=[]
    for key in SOURCES:
        rows=pd.read_csv(prior/'paths'/(key+'-targets.csv'),float_precision='round_trip').set_index('date')
        for scale in SCALES:
            k=route(key,scale)
            book={}
            for t,prime in books['RB40'].items():
                date=m.dates[t]
                row=features[t]
                initial=rows.loc[date,list(research.prev.SLEEVES[:-1])].to_numpy(dtype=float,copy=True)
                initial[4]*=2. if guard[t] else 1.
                original=research.dr.x1.expand(initial,[.5,.5])
                limit=max(.55,row['euler'][0])
                def effective(v):
                    w=v.copy()
                    w[4]*=.5 if guard[t] else 1.
                    return research.prev.euler(research.prev.collapse(w),row['cov'])[0]
                scaled=scale*original
                observed=effective(scaled)
                state='SCALED'
                if observed>limit+2e-9:
                    scaled=original
                    state='FALLBACK_ORIGINAL'
                    if effective(scaled)>limit+2e-9:
                        scaled=prime.copy()
                        state='FALLBACK_RB40'
                assert effective(scaled)<=limit+2e-9
                book[t]=scaled
                audits.append(dict(route=k,source=key,date=date,tradable=t+1<len(m.dates),scale=scale,
                    disposition=state,requested_euler=observed,equity_limit=limit,
                    actual_euler=effective(scaled),source_pre_guard_capital=original.sum(),
                    actual_pre_guard_capital=scaled.sum(),source_sigma=rows.at[date,'risk']))
            research.replay(out,m,k,book,guard,'matched',features)
    research.save(out/'scale_audit.csv',pd.DataFrame(audits))


def load(where,key):
    fields=['date','nav','bps','mode','turnover','cost','w_BIL','w_SPY','w_QQQ']
    allrows=pd.read_csv(where/'paths'/(key+'.csv.gz'),usecols=fields,float_precision='round_trip')
    return {(b,mode):f for (b,mode),f in allrows.groupby(['bps','mode'])}


def pair_bootstrap(a,b,idx,lengths,yr):
    def from_blocks(r):
        c=np.r_[0.,np.cumsum(np.tile(np.log1p(r),2))]
        return np.expm1((c[idx+lengths]-c[idx]).sum(axis=1)/yr)
    sample=from_blocks(a)-from_blocks(b)
    quantiles=np.quantile(sample,[.025,.975,.025/25,1.-.025/25])
    return dict(cagr_delta=np.expm1(np.log1p(a).sum()/yr)-np.expm1(np.log1p(b).sum()/yr),
                lo95=quantiles[0],hi95=quantiles[1],adjusted_lo=quantiles[2],
                adjusted_hi=quantiles[3],p_positive=np.mean(sample>0.))


def analyze(out,prior,m):
    d,windows=slices(m)
    rf=m.cash_returns[m.start:]
    stores={k:load(prior,k) for k in (*SOURCES,'SPY','A0','B')}
    for s in SCALES:
        for k in SOURCES:
            stores[route(k,s)]=load(out,route(k,s))
    result,stats,pairs,influence=[],[],[],[]
    y=years(d)
    n=len(d)
    lengths=np.minimum(63,n-np.arange(0,n,63))
    idx=np.random.default_rng(20261275).integers(n,size=(10000,len(lengths)))
    for scale in SCALES:
        for source in SOURCES:
            key=route(source,scale)
            controls=['A0','B',source]
            if source!='RB40':
                controls.append(route('RB40',scale))
            if source=='J-TREND':
                controls.append(route('J-MV',scale))
            for clock,f in stores[key].items():
                bps,mode=clock
                a=returns(f)
                spy=returns(stores['SPY'][clock])
                parent=returns(stores['A0'][clock])
                assert len(f)==4654 and f.date.tolist()==d.tolist()
                for label in ('全期',*PERIODS):
                    mask=windows[label][0]
                    yr=years(d[mask])
                    base=risk_metrics(parent[mask],rf[mask],yr)
                    q=risk_metrics(a[mask],rf[mask],yr)
                    es_cap=1.05*base['daily_es95']
                    dd_ok=q['max_drawdown']<=.157748
                    es_ok=q['daily_es95']<=es_cap
                    spycagr=np.expm1(np.log1p(spy[mask]).sum()/yr)
                    result.append(dict(route=key,source=source,scale=scale,bps=bps,mode=mode,window=label,
                                date_count=mask.sum(),**q,dd_ok=dd_ok,es_ok=es_ok,
                                satisfies_risk=dd_ok and es_ok,spy_gap=spycagr-q['cagr'],
                                terminal_numeric=dd_ok and es_ok and q['cagr']>=spycagr and q['calmar']>=.7207,
                                conditional_es_cap=es_cap,delta_A0=q['cagr']-base['cagr'],
                                stock=(f.w_SPY+f.w_QQQ).to_numpy()[mask].mean(),cash=f.w_BIL.to_numpy()[mask].mean(),
                                beta=np.cov((a-rf)[mask],(spy-rf)[mask],ddof=1)[0,1]/np.var((spy-rf)[mask],ddof=1),
                                turnover=f.turnover.to_numpy()[mask & (d!=d.iloc[0]).to_numpy()].sum()/yr,
                                fees=f.cost.to_numpy()[mask].sum()))
                for ref in controls:
                    b=returns(stores[ref][clock])
                    target,sa,sb=match_scales(a,b,rf)
                    for form,x,z in [('raw',a,b),('equal',rf+sa*(a-rf),rf+sb*(b-rf))]:
                        for label in ('全期',*PERIODS):
                            mask=windows[label][0]
                            yr=years(d[mask])
                            pairs.append(dict(route=key,reference=ref,bps=bps,mode=mode,form=form,window=label,
                                matched_annual_vol=target*np.sqrt(252.) if form=='equal' else None,
                                scale_subject=sa if form=='equal' else 1.,scale_reference=sb if form=='equal' else 1.,
                                cagr_delta=np.expm1(np.log1p(x[mask]).sum()/yr)-np.expm1(np.log1p(z[mask]).sum()/yr)))
                        if bps!=10 or mode!='regular':
                            continue
                        stats.append(dict(route=key,reference=ref,form=form,**pair_bootstrap(x,z,idx,lengths,y)))
                        log=np.log1p(x)-np.log1p(z)
                        for category,labels in [('year',d.str[:4].unique()),('stress',STRESS)]:
                            parts={p:log[windows[p][0]].sum() for p in labels}
                            top=max(parts,key=parts.get)
                            influence.append(dict(route=key,reference=ref,form=form,category=category,
                                highest_label=top,removed_log_delta=parts[top],remaining_log_delta=log.sum()-parts[top]))
    for name,data in [('comparison',result),('paired_contrasts',pairs),('paired_uncertainty',stats),('leaveouts',influence)]:
        research.save(out/(name+'.csv'),pd.DataFrame(data))
    summary=pd.DataFrame(result).query('bps==10 and mode=="regular" and window=="全期"')
    evidence=pd.DataFrame(stats)
    lines=['# 固定风险资本降量的二级历史诊断','',
           '在查看 19 条初筛路径后，选择收益最高的 J-TREND，再冻结以下六条固定比例路径。三种基础配置沿用同一股票风险上限、月末时钟和商品保护，风险腿以原资本目标的 95% 或 90% 下单。剩余资金按 BIL 计息。','',
           '| 路径 | 净年化 | 最大回撤 | 日 ES95 | 股票实仓 | BIL 实仓 | 距 SPY | 通过两项风险约束 |',
           '|---|---:|---:|---:|---:|---:|---:|:---:|']
    for q in summary.itertuples():
        lines.append(f'| {q.route} | {q.cagr:.4%} | {q.max_drawdown:.4%} | {q.daily_es95:.4%} | {q.stock:.2%} | {q.cash:.2%} | {q.spy_gap:.4%} | {"是" if q.satisfies_risk else "否"} |')
    audit=pd.read_csv(out/'scale_audit.csv').query('tradable')
    failed=audit.disposition.ne('SCALED')
    summary_count=', '.join(f'{k} {int(v)} 月' for k,v in failed.groupby(audit.route).sum().items())
    lines.extend(['',f'每条路径共 222 个可成交月末。股票风险上限触发回退的月份分别为 {summary_count}。各月请求及实际股票风险份额、风险上限见 scale_audit.csv。'])
    lines.extend(['','## 同比例强对照',''])
    for s in SCALES:
        k=route('J-TREND',s)
        for ref in (route('RB40',s),route('J-MV',s)):
            row=evidence.query('route==@k and reference==@ref and form=="equal"').iloc[0]
            lines.append(f'- {k} 对 {ref} 在同比例、同实现波动下的净年化差为 {100*row.cagr_delta:+.3f} 个百分点。63 日配对区块对 25 组筛选校正的区间为 [{100*row.adjusted_lo:+.3f}, {100*row.adjusted_hi:+.3f}] 个百分点。')
    lines.extend(['','这组历史数据已用于挑选 J-TREND 与规定降量方向。同比例与等波动对照衡量现金使用与风险规模差异，历史区间不能作为独立前瞻确认。95% 与 90% 两种固定比例只能描述这两个点的表现。'])
    (out/'findings.md').write_text('\n'.join(lines)+'\n',encoding='utf8')


def main():
    parser=ArgumentParser()
    parser.add_argument('--out',type=Path,default=research.OUT)
    prior=parser.parse_args().out
    out=prior/'fixed-scale'
    freeze(out,prior)
    m,books,flags,guard,features=research.context()
    construct(out,prior,m,books,features,guard)
    analyze(out,prior,m)


if __name__=='__main__':
    main()
