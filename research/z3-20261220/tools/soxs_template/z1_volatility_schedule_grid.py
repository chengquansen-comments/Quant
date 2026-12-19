"""Complete cadence and drift-band grid for the frozen Z1 reallocation study."""

from datetime import date,datetime,timezone
from itertools import product
from math import isclose
from pathlib import Path

import numpy as np

from tools.data_center.storage import atomic_write
from . import z1_audit_engine as engine
from . import z1_volatility_split as split
from .backtest_catalog import read_json
from .outer_research_study import save,sha
from .z1_audit_statistics import csv_write,indices,read_marks


STUDY='z1-volatility-schedule-grid'
PRIOR='z1-volatility-split_20261129T152859_297446Z'
LOOKBACKS=(20,40,60,90,120,180,252)
CYCLES=('day','week','2week','month','2month','quarter','half','year')
BANDS=(0,2.5,5,7.5,10,15,20,25,30)
VARIABLE=('inverse','anchor','downside','ewma','fixed_vol40','anchor_vol40')
METHODS=tuple(product(VARIABLE,LOOKBACKS))+(('fixed55',0),('fixed45',0),('cash20',0))
RULES=tuple((method,k,cycle,band) for (method,k),cycle,band in product(METHODS,CYCLES,BANDS))
BASE=('fixed55',0,'month',2.5)
LABEL={'inverse':'标准倒波动','anchor':'锚定平方根','downside':'下行波动','ewma':'指数加权',
       'fixed_vol40':'固定分仓＋波动目标','anchor_vol40':'锚定分仓＋波动目标',
       'fixed55':'固定55/45','fixed45':'固定45/55','cash20':'固定55/45＋两成现金'}
CYCLE_LABEL=dict(day='日检',week='周检',month='月检',quarter='季检',half='半年检',year='年检',
                 **{'2week':'双周检','2month':'双月检'})


def weights(prices):
    r=prices[1:]/prices[:-1]-1
    n=len(prices)
    all_targets={('fixed55',0):np.tile([.55,.45],(n,1)),('fixed45',0):np.tile([.45,.55],(n,1)),
                 ('cash20',0):np.tile([.44,.36],(n,1))}
    for k in LOOKBACKS:
        c=np.empty((n-k,2,2))
        sigma=np.empty((n-k,2));down=sigma.copy();ewma=sigma.copy()
        kernel=2.**(-(k-1-np.arange(k))/20);kernel/=kernel.sum()
        for i in range(k,n):
            h=r[i-k:i];j=i-k
            c[j]=np.cov(h,rowvar=False,ddof=1)
            sigma[j]=np.sqrt(np.maximum(np.diag(c[j]),0.))
            down[j]=np.sqrt(np.mean(np.minimum(h,0.)**2,axis=0))
            d=h-(kernel[:,None]*h).sum(axis=0)
            ewma[j]=np.sqrt((kernel[:,None]*d**2).sum(axis=0)/(1-kernel@kernel))
        def sized(w):
            v=np.sqrt(np.maximum(0.,np.einsum('ij,ijk,ik->i',w,c,w))*252)
            return w*np.minimum(1.,.40/np.maximum(v,1e-6))[:,None]
        for name,vol,prior,power in (('inverse',sigma,[.5,.5],-1),('anchor',sigma,[.55,.45],-.5),
                                     ('downside',down,[.55,.45],-.5),('ewma',ewma,[.55,.45],-.5)):
            score=np.array(prior)*np.maximum(vol,1e-6)**power
            jm=np.clip(score[:,0]/score.sum(axis=1),.35,.65)
            w=np.column_stack((jm,1-jm))
            all_targets[name,k]=np.vstack((np.tile([.55,.45],(k,1)),w))
            if name=='anchor':all_targets['anchor_vol40',k]=np.vstack((np.tile([.55,.45],(k,1)),sized(w)))
        all_targets['fixed_vol40',k]=np.vstack((np.tile([.55,.45],(k,1)),sized(np.tile([.55,.45],(n-k,1)))))
    return np.stack([all_targets[k] for k in METHODS])


def fund(equity, held, goal, gross, fee):
    """Resolve the same post-fee self-financing equation as the scalar benchmark."""
    implied=goal*equity[:,None]-held
    after=np.full_like(equity,np.nan)
    for signed in ((1,1),(1,-1),(-1,1),(-1,-1)):
        sign=np.array(signed)
        denominator=1.+fee*((goal*sign)@gross)
        ok=(denominator>0)&np.isnan(after)
        where=np.flatnonzero(ok)
        if not len(where):continue
        cost=fee*((implied[ok]*sign)@gross)/denominator[ok]
        value=equity[ok]-cost
        diff=goal[ok]*value[:,None]-held[ok]
        keep=(cost>=-equity[ok]*1e-13)&(np.min(diff*sign,axis=1)>=-equity[ok]*1e-13)&(value>0)
        after[where[keep]]=value[keep]
    size=after[:,None]*goal
    nominal=np.abs(size-held)@gross
    cash=after-size.sum(axis=1)
    if np.any(~np.isfinite(after)) or not np.allclose(size.sum(axis=1)+cash+fee*nominal,equity,rtol=1e-11,atol=1e-8):
        raise ValueError('allocation batch failed the cash identity')
    return size,np.maximum(cash,0.),nominal


def compare(days,p,g,target,begin,end,fee,delay):
    size=len(RULES)
    index={m:i for i,m in enumerate(METHODS)}
    choice=np.array([index[a,b] for a,b,_,_ in RULES])
    clock=np.array([CYCLES.index(c) for _,_,c,_ in RULES])
    band=np.array([b/100 for *_,b in RULES])
    review=np.array([[c in row for c in CYCLES] for row in engine.clocks(days)])
    if begin<max(LOOKBACKS)+1:raise ValueError('insufficient lead-in before scoring')
    init=target[choice,begin-1]
    units=100000*init/p[begin]
    cash=100000*(1-init.sum(axis=1))
    pending=np.full(size,-1,dtype=np.int64); signal=pending.copy()
    nav=np.full(size,100000.); peak=nav.copy(); dd=np.zeros(size)
    sum_r=np.zeros(size); sum_sq=np.zeros(size); turns=np.zeros(size); reserve=np.zeros(size)
    events=np.zeros(size,dtype=np.int64); max_gross=np.zeros(size)
    for i in range(begin,end):
        prior=nav
        holding=units*p[i]
        nav=holding.sum(axis=1)+cash
        done=pending==i
        if done.any():
            wanted=target[choice[done],signal[done]]
            holding[done],cash[done],notional=fund(nav[done],holding[done],wanted,g[i],fee)
            turns[done]+=notional/nav[done]
            events[done]+=1
            units[done]=holding[done]/p[i]
            nav[done]=holding[done].sum(axis=1)+cash[done]
            pending[done]=-1
        weight=holding/nav[:,None]
        reserve+=cash/nav
        max_gross=np.maximum(max_gross,weight@g[i])
        now=target[choice,i]
        difference=weight-now
        gap=np.maximum(np.max(np.abs(difference),axis=1),np.abs(difference.sum(axis=1)))
        if i>begin:
            eligible=review[i,clock]&~done&(pending==-1)&(gap>band+1e-12)
            pending[eligible]=i+delay
            signal[eligible]=i
            returns=nav/prior-1
            sum_r+=returns
            sum_sq+=returns**2
        peak=np.maximum(peak,nav)
        dd=np.maximum(dd,1-nav/peak)
    years=(date.fromisoformat(days[end-1])-date.fromisoformat(days[begin])).days/365.25
    n=end-begin-1
    cagr=(nav/100000)**(1./years)-1
    if dd.min()<=0:
        raise ValueError('unexpected zero drawdown in declared comparison window')
    return dict(cagr=cagr,drawdown=dd,calmar=cagr/dd,annual_turnover=turns/years,events=events,
                cash_average=reserve/(n+1),max_gross=max_gross,total=nav/100000-1,
                annual_vol=np.sqrt(np.maximum(0.,(sum_sq-sum_r**2/n)/(n-1))*252))


def row_at(group,i):
    return {k:int(v[i]) if k=='events' else float(v[i]) for k,v in group.items()}


def summarize(out):
    baseline=RULES.index(BASE)
    gaps={}
    for delay,stage in out.items():
        gaps[delay]={w:np.minimum(*(g[w]['calmar']-g[w]['calmar'][baseline] for g in stage.values())) for w in split.WINDOWS}
    all_six=np.minimum.reduce([gaps[d][w] for d in gaps for w in ('earlier','full','late')])
    steady=np.minimum(gaps['1']['full'],gaps['2']['full'])
    best_late=np.minimum(gaps['1']['late'],gaps['2']['late'])

    def pack(i):
        a,k,b,c=RULES[i]
        return dict(method=a,lookback=k,cycle=b,band=c,minimum_both_delays_full=float(steady[i]),
                    minimum_both_delays_late=float(best_late[i]),
                    minimum_windows_delays_costs=float(all_six[i]),
                    metrics={d:{cc:{w:row_at(x,i) for w,x in windows.items()}
                                 for cc,windows in costs.items()} for d,costs in out.items()})

    rotation={}
    variable=[i for i,r in enumerate(RULES) if r[0] in VARIABLE]
    for field,values,col in (('cycle',CYCLES,2),('band',BANDS,3),('estimator',LOOKBACKS,1)):
        view=rotation[field]={}
        for value in values:
            possible=[i for i in variable if RULES[i][col]==value]
            maxim=max(possible,key=lambda i:gaps['1']['full'][i])
            robust=max(possible,key=lambda i:steady[i])
            view[str(value)]=dict(best_full_next_close=pack(maxim),best_full_two_delays=pack(robust),
                                  qualifies_all=int(np.count_nonzero(all_six[possible]>0)))
    order=sorted(variable,key=lambda n:-gaps['1']['earlier'][n])
    first=order[0]
    return dict(total=len(RULES),dynamic=len(variable),winners=rotation,
                qualified_all_windows=[pack(i) for i in order if all_six[i]>0],
                best_full=pack(max(variable,key=lambda i:gaps['1']['full'][i])),
                best_full_two_delays=pack(max(variable,key=lambda i:steady[i])),
                best_late_two_delays=pack(max(variable,key=lambda i:best_late[i])),
                training_choice=pack(first),baseline=pack(baseline))


def readable(item):
    x=LABEL[item['method']]; k=f"{item['lookback']}日 " if item['lookback'] else ''
    return f"{k}{x} · {CYCLE_LABEL[item['cycle']]} {item['band']:g}点"


def show_report(report):
    def pair(item,w,d,field='calmar',fmt='.2f'):
        return '／'.join(format(item['metrics'][d][c][w][field],fmt) for c in split.FEES)
    lines=['# Z1 波动率分仓周期和阈值全表','',f"共 {report['total']:,} 个预设组合。估计日数、交易周期和偏差门槛交叉，另含固定配置对照。"
           '主要结果保持 2022 年起、原始共同收盘、两种成本和下一／再下一共同收盘执行。现金方案与全投方案分别列出参数。', '',
           '图表每行的最好方案是已见历史排名。两个成本下同时改善用于描述稳健性，不能作为独立验证。', '',
           f"相对固定 55/45 月检 2.5 点，在 2022–2023、2024 年以来及全窗、两种费用和两种时钟全都胜出的动态配置为 {len(report['qualified_all_windows'])} 个。"]
    for key,title in (('cycle','按调仓周期'),('band','按调仓阈值'),('estimator','按估计窗口')):
        lines+=['',f'## {title}','','| 分组 | 两档延迟全窗筛得领先者 | 全窗 T+1 Calmar | 全窗 T+2 Calmar | 2024起 T+1 Calmar | 外层年化调拨名义 |',
                 '|---|---|---:|---:|---:|---:|']
        for value,row in report['winners'][key].items():
            x=row['best_full_two_delays']
            label=CYCLE_LABEL[value] if key=='cycle' else value
            lines.append(f"| {label} | {readable(x)} | {pair(x,'full','1')} | {pair(x,'full','2')} | {pair(x,'late','1')} | {pair(x,'full','1','annual_turnover','.2%')} |")
    lines+=['','## 固定基准与整体代表','', '| 定义 | 配置 | 全窗 T+1 | 全窗 T+2 | 2024起 T+1 |', '|---|---|---:|---:|---:|']
    for key,title in (('baseline','原 Z1'),('best_full','全窗最高'),('best_full_two_delays','两档延迟全窗领先'),
                      ('best_late_two_delays','两档延迟后段领先'),('training_choice','只用2022–2023挑选')):
        x=report[key]
        lines.append(f"| {title} | {readable(x)} | {pair(x,'full','1')} | {pair(x,'full','2')} | {pair(x,'late','1')} |")
    lines+=['','全表逐成本、窗口与时钟保存。真实合约段用于诊断，短窗与已见历史在此仍不能独立验证。']
    return '\n'.join(lines)+'\n'


def run():
    source,original,hashes=split.source()
    previous=split.ROOT/'research'/PRIOR
    old=read_json(previous/'results.json')
    if old['protocol_sha256']!=sha(previous/'protocol.json'):
        raise ValueError('volatility study binding mismatch')
    hashes.update({str(previous/k):sha(previous/k) for k in ('protocol.json','results.json')})
    hashes.update({str(f):sha(f) for f in (Path(__file__),Path(split.__file__),Path(engine.__file__))})
    folder=split.ROOT/'research'/f'{STUDY}_{datetime.now(timezone.utc):%Y%m%dT%H%M%S_%fZ}'
    folder.mkdir(parents=True,exist_ok=False)
    save(folder,'protocol.json',dict(strategy_id=STUDY,baseline=BASE,windows=split.WINDOWS,source_runs=[split.SOURCE,PRIOR],
         data_visibility=dict(hashes=hashes,all_windows_are_previously_seen=True),costs=split.FEES,
         parameters=dict(methods=METHODS,lookbacks=LOOKBACKS,cycles=CYCLES,bands_pp=BANDS,capital_bound=[.35,.65],target_vol=.4),
         execution='预热到建账前最后一收盘。至少偏离阈值加浮点容差才在下一或再下一共同收盘按已冻结目标调拨。'
                   '现金和两条份额共同检查，按原名义收费。日检若有待归位目标先完成它。无外层融资。',
         scoring='全量扫描，先报全窗两档执行敏感性，再看两阶段及真实合约短段。另用早段挑出代表。'
                 '全通过要求两个窗口加全窗、两成本和两延迟下 Calmar 都严格优于事前基准。'))
    digest=sha(folder/'protocol.json')
    print('RUN',folder,len(RULES),flush=True)
    try:
        output={str(d):{} for d in (1,2)}
        for c,fee in split.FEES.items():
            days,p,g=read_marks(source,c)
            t=weights(p)
            prefix=500
            if not np.allclose(t[:,:prefix],weights(p[:prefix]),rtol=0.,atol=0.):
                raise ValueError('targets depend on future history')
            for key in output:
                values=output[key][c]={}
                for w,b in split.WINDOWS.items():
                    a,z=indices(days,b)
                    values[w]=compare(days,p,g,t,a,z,fee,int(key))
            i=RULES.index(BASE)
            for k in ('cagr','drawdown','calmar','annual_turnover'):
                for delay,window in (('1','full'),('2','delayed')):
                    if not isclose(output[delay][c]['full'][k][i],old['scenarios'][c]['z1'][window][k],rel_tol=1e-11,abs_tol=1e-10):
                        raise ValueError('vectorized baseline parity failed')
            for before,after in (('inverse_252',('inverse',252)),('anchor_60',('anchor',60)),
                                 ('downside_60',('downside',60)),('ewma_60',('ewma',60)),
                                 ('fixed_vol40',('fixed_vol40',60)),('anchor_60_vol40',('anchor_vol40',60)),('cash_20',('cash20',0))):
                k=RULES.index((*after,'month',2.5))
                if not isclose(output['1'][c]['full']['calmar'][k],old['scenarios'][c][before]['full']['calmar'],rel_tol=1e-11,abs_tol=1e-10):
                    raise ValueError(f'cash/volatility prior mismatch {c} {before}')
            print('CHECKED',c,flush=True)
        report=summarize(output)
        rows=[dict(delay=delay,cost=c,window=w,method=n,lookback=k,cycle=clock,band_pp=band,**row_at(g,i))
              for delay,group in output.items() for c,cost in group.items() for w,g in cost.items()
              for i,(n,k,clock,band) in enumerate(RULES)]
        csv_write(folder/'grid.csv',rows)
        atomic_write(folder/'report.md',show_report(report).encode())
        save(folder,'results.json',dict(strategy_id=STUDY,protocol_sha256=digest,summary=report,
             artifacts_sha256={n:sha(folder/n) for n in ('report.md','grid.csv')},
             verification=dict(prior_rules_reproduced=True,causal_prefix=True,fees_reconciled=True)))
    except Exception as error:
        save(folder,'failed_run.json',dict(protocol_sha256=digest,error=type(error).__name__,detail=str(error)))
        raise
    print('COMPLETE',folder,flush=True)


if __name__=='__main__':
    run()
