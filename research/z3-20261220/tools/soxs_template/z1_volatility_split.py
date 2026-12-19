"""Separate relative risk weights from the total cash budget on Z1's frozen sleeves."""

from dataclasses import asdict,dataclass
from datetime import datetime,timezone
from math import fsum,isclose
from pathlib import Path

import numpy as np

from tools.data_center.storage import atomic_write
from . import z1_audit_engine as engine
from .backtest_catalog import read_json
from .decade_credit_study import verify_hashes
from .outer_research_study import save,sha
from .z1_audit_statistics import csv_write,indices,read_marks
from .z1_risk_budget_study import stress_prices


ROOT=Path(__file__).resolve().parents[2]/'data/local/soxs_template'
SOURCE='jm8-v7-allocation_20261129T124718_500908Z'
STRATEGY='z1-volatility-split'
FEES={'main':.001,'stress':.003}
ANCHOR=np.array([.55,.45])
FLOOR,CEILING,BAND,VOL_LIMIT=.35,.65,.025,.40
WINDOWS={'full':('2022-01-03','2026-11-18'),'earlier':('2022-01-03','2023-12-29'),
         'late':('2024-01-02','2026-11-18'),'native':('2026-07-29','2026-11-18')}


@dataclass(frozen=True)
class Method:
    mode: str='fixed'
    cash: str='none'
    anchor_jm8: float=.55
    band: float=BAND


RULES={'z1':Method(), 'fixed45_every_month':Method(anchor_jm8=.45,band=0.),
       'inverse_252':Method('inverse_252'), 'anchor_60':Method('anchor_60'),
       'downside_60':Method('downside_60'), 'ewma_60':Method('ewma_60'),
       'cash_20':Method(cash='fixed20'), 'fixed_vol40':Method(cash='vol40'),
       'anchor_60_vol40':Method('anchor_60','vol40')}
TEXT={'z1':'Z1 55/45','fixed45_every_month':'45/55 每月归位',
      'inverse_252':'252 日标准倒波动','anchor_60':'60 日锚定平方根倒波动',
      'downside_60':'60 日锚定下行波动','ewma_60':'60 日锚定指数加权波动',
      'cash_20':'55/45 ＋固定两成现金','fixed_vol40':'55/45 ＋40%波动目标',
      'anchor_60_vol40':'60 日锚定倒波动 ＋40%波动目标'}


def source():
    p=ROOT/'research'/SOURCE
    artifact=ROOT/'backtest_catalog'/SOURCE/'backtest_record.json'
    bound=read_json(artifact)['artifacts_sha256']
    old=read_json(p/'results.json')
    if old['protocol_sha256']!=bound['protocol.json']:
        raise ValueError('frozen allocation protocol mismatch')
    marks=p/'paired_marks.json'
    hashes={str(p/n):h for n,h in bound.items()}
    hashes[str(marks)]=old['evidence_sha256']['paired_marks.json']
    hashes.update({str(k):sha(k) for k in (artifact,Path(__file__),Path(engine.__file__),Path(stress_prices.__code__.co_filename),Path(read_marks.__code__.co_filename))})
    verify_hashes(hashes)
    return read_json(marks),old,hashes


def estimates(prices):
    returns=prices[1:]/prices[:-1]-1
    n=len(prices)
    covariance=np.full((n,2,2),np.nan)
    vols={k:np.full((n,2),np.nan) for k in ('inverse_252','anchor_60','downside_60','ewma_60')}
    kernel=2.**(-(59-np.arange(60))/20)
    kernel/=kernel.sum()
    for i in range(60,n):
        history=returns[i-60:i]
        covariance[i]=np.cov(history,rowvar=False,ddof=1)
        vols['anchor_60'][i]=np.sqrt(np.maximum(np.diag(covariance[i]),0.))
        vols['downside_60'][i]=np.sqrt(np.mean(np.minimum(history,0.)**2,axis=0))
        deviation=history-(kernel[:,None]*history).sum(axis=0)
        vols['ewma_60'][i]=np.sqrt((kernel[:,None]*deviation**2).sum(axis=0)/(1.-kernel@kernel))
        if i>=252:
            vols['inverse_252'][i]=np.std(returns[i-252:i],axis=0,ddof=1)
    return covariance,vols


def allocations(method, covariance, vols):
    length=len(covariance)
    w=np.tile([method.anchor_jm8,1-method.anchor_jm8],(length,1))
    if method.mode!='fixed':
        r=vols[method.mode]
        factor=np.array([.5,.5]) if method.mode=='inverse_252' else ANCHOR
        power=-1. if method.mode=='inverse_252' else -.5
        usable=np.isfinite(r).all(axis=1)
        score=factor*np.maximum(r[usable],1e-6)**power
        w[usable,0]=np.clip(score[:,0]/score.sum(axis=1),FLOOR,CEILING)
        w[usable,1]=1-w[usable,0]
    adjusted=np.ones(length)
    if method.cash=='fixed20':
        adjusted[:]=.8
    elif method.cash=='vol40':
        usable=np.isfinite(covariance).all(axis=(1,2))
        vol=np.sqrt(np.maximum(0.,np.einsum('ij,ijk,ik->i',w[usable],covariance[usable],w[usable]))*252)
        adjusted[usable]=np.minimum(1.,VOL_LIMIT/np.maximum(vol,1e-6))
    return w*adjusted[:,None]


def settle(equity, holding, target, gross, fee):
    """Resolve marked post-fee equity and retain its residual as separate cash."""
    def gap(value):
        return value+fee*float(np.abs(value*target-holding)@gross)-equity
    low,high=0.,equity
    if gap(low)>0:
        raise ValueError('insufficient equity to fund allocation')
    for _ in range(52):
        x=(low+high)/2
        if gap(x)>0:high=x
        else:low=x
    new=(low+high)/2*target
    notional=float(np.abs(new-holding)@gross)
    cash=equity-float(new.sum())-fee*notional
    if cash<-equity*1e-12 or not isclose(float(new.sum())+max(0.,cash)+notional*fee,equity,rel_tol=1e-12):
        raise ValueError('capital did not reconcile')
    return new,max(cash,0.),notional,notional*fee


def replay(dates, price, gross, goals, method, *, begin, end, fee, delay=1, fraction=1.):
    close=goals[begin-1] if begin else goals[begin]
    capital=100_000.
    units=capital*close/price[begin]
    cash=capital*(1-close.sum())
    queued=None
    ledger=[]; trades=[]
    for i in range(begin,end):
        before=units*price[i]
        equity=float(before.sum())+cash
        executed=False
        if queued is not None and queued[0]==i:
            _,signal,target=queued
            actual=before/equity
            choice=actual+(target-actual)*fraction
            before,cash,total,charge=settle(equity,before,choice,gross[i],fee)
            units=before/price[i];queued=None;executed=True
            # Each signed dollar describes sleeve cash change, not physical execution capacity.
            trades.append((dates[i],signal,total/equity,charge,float(before[0]-actual[0]*equity)))
            equity=float(before.sum())+cash
        current=before/equity
        future=goals[i]
        if (i>begin and dates[i][:7]!=dates[i-1][:7] and not executed and
                max(float(np.max(np.abs(current-future))),abs(float(current.sum()-future.sum())))>method.band+1e-12):
            queued=(i+delay,dates[i],future)
        ledger.append(dict(date=dates[i],nav=equity,jm8=float(current[0]),v7=float(current[1]),
                           reserve=float(cash/equity),gross=float(current@gross[i]),
                           target_jm8=float(future[0]),target_v7=float(future[1])))
    return ledger,trades


def metrics(rows, trades, cov):
    dates=[r['date'] for r in rows]
    w=np.array([[r['jm8'],r['v7']] for r in rows])
    contributions=w*np.einsum('ijk,ik->ij',cov,w)
    variance=contributions.sum(axis=1)
    rc=np.divide(contributions[:,0],variance,out=np.full(len(w),np.nan),where=variance>0)
    block=engine.nav_stats([r['nav'] for r in rows],dates,[r['gross'] for r in rows],[t[2] for t in trades])
    return dict(block,rebalances=len(trades),cash_average=float(np.mean([r['reserve'] for r in rows])),
                jm8_average=float(w[:,0].mean()),v7_average=float(w[:,1].mean()),
                median_estimated_jm8_variance_contribution=float(np.nanmedian(rc)),
                observed_jm8_range=[float(w[:,0].min()),float(w[:,0].max())],
                paid_fee=fsum(t[3] for t in trades))


def build_summary(dat,old):
    outputs,stressed,rows,events={},{},[],[]
    for c,fee in FEES.items():
        date,p,g=read_marks(dat,c)
        cov,vol=estimates(p)
        main_start,main_end=indices(date,WINDOWS['full'])
        all_stress=stress_prices(p[main_start:main_end],date[main_start:main_end])
        # Shock prices are scenario data. Every rule re-estimates its own targets using only the synthetic prefix.
        all_inputs={}
        for tag,paths in all_stress.items():
            levels=p.copy()
            levels[main_start:main_end]=paths*p[main_start]
            sc,sv=estimates(levels)
            all_inputs[tag]=(levels,sc,sv)
        outputs[c]={}; stressed[c]={}
        for name,m in RULES.items():
            t=allocations(m,cov,vol)
            destination=outputs[c][name]={}
            for w,v in WINDOWS.items():
                begin,end=indices(date,v)
                hist,trades=replay(date,p,g,t,m,begin=begin,end=end,fee=fee)
                destination[w]=metrics(hist,trades,cov[begin:end])
                rows.extend(dict(cost=c,rule=name,window=w,**r) for r in hist)
                events.extend(dict(cost=c,rule=name,window=w,executed=day,signal=s,turnover=turn,fee=f,
                                   jm8_capital_change=v) for day,s,turn,f,v in trades)
            trial,tx=replay(date,p,g,t,m,begin=main_start,end=main_end,fee=fee,delay=2)
            destination['delayed']=metrics(trial,tx,cov[main_start:main_end])
            trial,tx=replay(date,p,g,t,m,begin=main_start,end=main_end,fee=fee,delay=3,fraction=.5)
            destination['delay3_half_fill']=metrics(trial,tx,cov[main_start:main_end])
            stats=stressed[c][name]={}
            for s,(pp,sc,sv) in all_inputs.items():
                synthetic,tape=replay(date,pp,g,allocations(m,sc,sv),m,begin=main_start,end=main_end,fee=fee)
                stats[s]=metrics(synthetic,tape,sc[main_start:main_end])
            # Risk estimates and allocation are observable at the close, so a truncated input must preserve them.
            mid=main_start+200
            limited_c,limited_v=estimates(p[:mid])
            if not np.allclose(allocations(m,limited_c,limited_v),t[:mid],rtol=0.,atol=0.):
                raise ValueError(f'future observations altered allocation {c}/{name}')
        expected=old['scenarios']['1'][c]['since2022']['F55_month_2.5']
        for k in ('cagr','drawdown','calmar','annual_turnover'):
            if not isclose(outputs[c]['z1']['full'][k],expected[k],rel_tol=1e-10,abs_tol=1e-10):
                raise ValueError(f'frozen Z1 parity failed {c}/{k}')
    return outputs,stressed,rows,events


def table(group,window,native=False):
    cols=[('total','.2%') if native else ('cagr','.2%'),('drawdown','.2%'),('calmar','.2f'),('annual_vol','.2%'),
          ('annual_turnover','.2%'),('cash_average','.2%'),('median_estimated_jm8_variance_contribution','.2%')]
    rows=['| 规则 | '+('累计收益' if native else '年化收益')+' 主／压力 | 回撤 | Calmar | 实现波动率 | 年化调拨名义 | 平均现金 | JM8 估计方差贡献中位 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|']
    for n in RULES:
        vals=[group[c][n][window] for c in FEES]
        rows.append('| '+' | '.join([TEXT[n],*['／'.join('—' if s[k] is None else format(s[k],f) for s in vals) for k,f in cols]])+' |')
    return rows


def run():
    dat,original,hashes=source()
    folder=ROOT/'research'/f'{STRATEGY}_{datetime.now(timezone.utc):%Y%m%dT%H%M%S_%fZ}'
    folder.mkdir(parents=True,exist_ok=False)
    save(folder,'protocol.json',dict(strategy_id=STRATEGY,baseline='z1',source_run=SOURCE,windows=WINDOWS,
         data_visibility=dict(hashes=hashes,first_shared_mark=min(dat['closes']),historical='已见历史'),
         parameters=dict(methods={n:asdict(m) for n,m in RULES.items()},common_band=BAND,price_initial=100_000,
                         risk_window=60,anchored_elasticity=.5,half_life=20,inverse_bounds=[FLOOR,CEILING],
                         max_ann_vol=VOL_LIMIT,shocks=['volatility_1p5','correlation_0p8','joint_gap']),costs=FEES,
         execution='首次净权重用此前最后共同收盘目标。以后只在每月首个共同收盘检查目标偏离，下一个共同收盘按新估值扣费。'
                   '同一阈值同时检查现金和两条份额。按份额变化绝对值乘各腿名义倍数计费，闲置现金零息，从不借入资金。'
                   '迟一天和再迟两天只填一半是压力口径，不重述真实容量。',
         scoring='只执行预设比较。用全窗、前段、2024年起和真实合约分别看净收益、回撤和换手；'
                 '用相同冲击重算风险输入。分仓只比较相对资金分配，整体降仓与静态现金分别作对照。'))
    digest=sha(folder/'protocol.json')
    print('RUN',folder,flush=True)
    try:
        out,stress,rows,events=build_summary(dat,original)
        csv_write(folder/'allocation_ledger.csv',rows)
        csv_write(folder/'transfer_ledger.csv',events)
        lines=['# Z1 波动率分仓和总风险分配复核','',
               '在冻结的 JM8 与晴雨 V7 份额上，只改变资本配比和保留现金方式。纯倒波动从等权基底估计，锚定版以 55/45 为资本基底。'
               '下行波动用负收益的平方平均根，指数加权波动使用 60 个交易日和 20 日半衰期。所有相对权重限制 35%–65%。', '',
               '总波动目标使用近 60 日子组合协方差，只在预计 40% 以上保留现金，每月执行且无外层杠杆。该目标用于研究估计，'
               '实际持有风险会随波动跳动。方差贡献使用账面权重和同口径滚动协方差。'
               ' [等风险贡献原文](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1271972)']
        for k,title in (('full','2022年起'),('earlier','2022–2023'),('late','2024年起'),('native','真实合约重叠段'),
                        ('delayed','再晚一个共同收盘'),('delay3_half_fill','第三个共同收盘只调一半')):
            lines+=['',f'## {title}','',*table(out,k,k=='native')]
        lines+=['','三类人为冲击保存为独立结果，不能与历史回撤混用。全样本已被研究接触。组合份额调拨与过账约束属于模拟。']
        atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())
        save(folder,'results.json',dict(strategy_id=STRATEGY,protocol_sha256=digest,scenarios=out,stress=stress,
             artifacts_sha256={n:sha(folder/n) for n in ('report.md','allocation_ledger.csv','transfer_ledger.csv')},
             verification=dict(frozen_z1_reproduced=True,causal_prefix=True)))
    except Exception as error:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(error).__name__,detail=str(error)))
        raise
    print('COMPLETE',folder,flush=True)


if __name__=='__main__':
    run()
