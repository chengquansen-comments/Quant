"""Recover the outer candidate family and run frozen selection and bootstrap diagnostics."""

from itertools import combinations, product
from pathlib import Path
from statistics import NormalDist
import csv
import sys

import numpy as np

from tools.data_center.storage import atomic_write
from . import z1_audit_engine as e
from . import z1_audit_inputs as spec
from .backtest_catalog import read_json
from .outer_research_study import save, sha

Z='F55_month_2.5'
BASE='F45_month_0'
COSTS=spec.COSTS


def read_marks(marks,cost):
    days=sorted(marks['closes'])
    panel=np.array([[marks[k][cost][d] for k in ('jm8','v7')] for d in days])
    return days,panel[:,:,0],panel[:,:,1]


def indices(days,bounds):
    a,b=(days.index(d) for d in bounds)
    return a,b+1


def cards(protocol):
    return {n:e.Rule(x['initial_jm7']/100,x['drift_pp']/100,x['clock'],x['lookback'],
                     x['floor_percent']/100,x['power']) for n,x in protocol['parameters']['cases'].items()}


def vol_cache(p,rules):
    keys={(r.lookback,r.floor,r.power) for r in rules.values() if r.lookback}
    return {key:e.vol_weights(p,*key) for key in keys}


def csv_write(path,rows):
    from io import StringIO
    stream=StringIO(newline='')
    fields=list(dict.fromkeys(k for r in rows for k in r))
    out=csv.DictWriter(stream,fieldnames=fields)
    out.writeheader();out.writerows(rows)
    atomic_write(path,stream.getvalue().encode())


def family(mark, formulas, window, reference=None):
    metrics={}
    daily={}
    max_error=0.
    discrepancies=[]
    for c,fee in COSTS.items():
        days,p,g=read_marks(mark,c)
        start,stop=indices(days,window)
        review= e.clocks(days)
        precalc=vol_cache(p,formulas)
        col=[]
        metrics[c]={}
        for k,r in formulas.items():
            v=precalc.get((r.lookback,r.floor,r.power))
            x=e.outer(days,p,g,r,start=start,stop=stop,fee_rate=fee,vol=v,reviews=review)
            row=e.stats(x,days[start:stop]); metrics[c][k]=row
            col.append(x['nav'][1:]/x['nav'][:-1]-1)
            if reference is not None:
                other=reference['scenarios']['1'][c]['since2022'][k]
                for field in ('cagr','calmar','drawdown'):
                    err=abs(row[field]-other[field])
                    max_error=max(err,max_error)
                    if err>1e-8:discrepancies.append(dict(cost=c,id=k,field=field,error=err))
        daily[c]=np.column_stack(col)
    return daily,metrics,days[start+1:stop],dict(max_abs_error=max_error,discrepancies=discrepancies)


def frontier(metrics):
    result=[]
    smallest=float('-inf')
    for k,v in sorted(metrics.items(),key=lambda pair:(pair[1]['drawdown'],-pair[1]['cagr'])):
        if v['cagr']>smallest:
            smallest=v['cagr'];result.append(k)
    return result


def summarize(metrics,p=.55):
    vals=np.asarray([x for x in metrics if x is not None])
    if not len(vals):return None
    return dict(zip(('min','p10','p25','median','p75','p90','max'),map(float,np.percentile(vals,[0,10,25,50,75,90,100]))))


def batch_calmar(r, annual=252):
    levels=np.vstack((np.zeros(r.shape[1]),np.log1p(r).cumsum(axis=0)))
    worst=-np.expm1((levels-np.maximum.accumulate(levels,axis=0)).min(axis=0))
    cagr=np.expm1(levels[-1]*annual/len(r))
    return np.divide(cagr,worst,out=np.full_like(cagr,np.nan),where=worst>0)


def pbo(daily, blocks, names):
    cut=np.array_split(np.arange(len(daily['main'])),blocks)
    rows=[]
    for folds in combinations(range(blocks),blocks//2):
        inside=np.concatenate([cut[i] for i in folds]); outside=np.concatenate([cut[i] for i in range(blocks) if i not in folds])
        train=np.minimum(*[batch_calmar(daily[c][inside]) for c in COSTS])
        test=np.minimum(*[batch_calmar(daily[c][outside]) for c in COSTS])
        winner=int(np.nanargmax(train))
        ordered=np.nan_to_num(test,nan=-np.inf)
        value=ordered[winner]
        rank=np.sum(ordered<value)+(np.sum(ordered==value)+1)/2
        quantile=float(rank/(len(names)+1))
        rows.append(dict(in_blocks=folds,winner=names[winner],train=float(train[winner]),test=float(test[winner]),rank_fraction=quantile))
    return dict(pbo=sum(r['rank_fraction']<.5 for r in rows)/len(rows),splits=rows)


def stationary_indices(rng, n, size, length):
    use=rng.integers(0,n,size=size)
    restart=rng.random(size)<1/length
    restart[0]=True
    ids=np.maximum.accumulate(np.where(restart,np.arange(size),0))
    return (use[ids]+np.arange(size)-ids)%n


def multiple_tests(matrix, names, n_sim, blocks, seed):
    rng=np.random.default_rng(seed)
    n=len(matrix)
    benchmark=names.index(BASE)
    target=names.index(Z)
    daily=matrix[:,target]
    s=daily.mean()/daily.std(ddof=1)
    standard=(daily-daily.mean())/daily.std(ddof=0)
    skew=float(np.mean(standard**3)); kur=float(np.mean(standard**4))
    product_sr=matrix.mean(axis=0)/matrix.std(axis=0,ddof=1)
    spread=float(np.std(product_sr[np.isfinite(product_sr)],ddof=1))
    ac=0.
    for k in range(1,21):
        ac+=float(np.dot(standard[k:],standard[:-k])/n)*(1-k/21)
    neff=max(2.,n/max(1.,1+2*ac))
    risk=(1-skew*s+(kur-1)*s*s/4)**.5
    normal=NormalDist()
    psr=lambda sh,size:normal.cdf((s-sh)*((size-1)**.5)/risk)
    cases={}
    for m in (10,100,2189,10000,100000):
        gamma=.5772156649
        cut=spread*((1-gamma)*normal.inv_cdf(1-1/m)+gamma*normal.inv_cdf(1-1/(np.e*m)))
        cases[str(m)]=dict(benchmark_daily=float(cut),iid=psr(cut,n),effective_n_sensitivity=psr(cut,neff))
    # Arithmetic daily differential. Hansen's consistent recentering retains low-performing means.
    d=matrix-matrix[:,benchmark,None]
    relevant=np.std(d,axis=0)>1e-14
    d=d[:,relevant]
    dbar=d.mean(axis=0)
    center=d-dbar
    out={}
    for m in blocks:
        counts=np.zeros((n_sim,n))
        for i in range(n_sim):
            counts[i]=np.bincount(stationary_indices(rng,n,n,m),minlength=n)
        sampled=counts@center/n
        deviation=np.maximum(np.std(sampled,axis=0,ddof=1)*np.sqrt(n),1e-15)
        critical=(2*np.log(np.log(n)))**.5
        student=np.sqrt(n)*dbar/deviation
        shift=np.where(student<-critical,dbar,0)
        reality_observed=max(0.,float(dbar.max()))
        spa_observed=max(0.,float(student.max()))
        reality=np.maximum(0,sampled.max(axis=1))
        spa=np.maximum(0,((sampled+shift)*np.sqrt(n)/deviation).max(axis=1))
        out[str(m)]=dict(white_p=(1+int(np.sum(reality>=reality_observed)))/(n_sim+1),
                         spa_consistent_p=(1+int(np.sum(spa>=spa_observed)))/(n_sim+1),
                         white_observed=reality_observed,spa_observed=spa_observed,compared=d.shape[1])
    return dict(z1_daily_sharpe=float(s),skew=skew,pearson_kurtosis=kur,n=n,effective_n_sensitivity=neff,
                psr_zero=psr(0,n),psr_zero_effective_n=psr(0,neff),
                psr_vs_fixed=psr(float(product_sr[benchmark]),n),psr_vs_fixed_effective_n=psr(float(product_sr[benchmark]),neff),
                dsr_zero_mean_scenarios=cases,stationary_tests=out,benchmark=BASE)


def inventory(protocol):
    root=spec.ROOT
    rows=[]
    for path in sorted((root/'research').iterdir()):
        if not path.is_dir() or not path.name.startswith(spec.SEARCH_DIRS):continue
        p=path/'protocol.json';result=path/'results.json'
        setup=read_json(p) if p.exists() else {}
        data=setup.get('parameters',{})
        for label in ('cases','grid','weights'):
            if isinstance(data.get(label),dict):break
        else:label=None
        rows.append(dict(run=path.name,cases=len(data[label]) if label else None,windows=setup.get('windows'),
                         protocol_sha256=sha(p) if p.exists() else None,results_sha256=sha(result) if result.exists() else None,
                         archived_failure=(path/'failed_run.json').exists(),asset_leg=setup.get('parameters',{}).get('crypto')))
    # Inventory counts artifacts and explicit declared cases; it cannot count abandoned or overwritten trials.
    return dict(outer_runs=rows,aggregate_declared_case_rows=sum(x['cases'] or 0 for x in rows),
                inner_research_directory_counts={k:len([p for p in path.iterdir() if p.is_dir()]) for k,path in (
                    ('jm7_btc',Path('data/local/market_research/jm7_btc')),('jm8',Path('data/local/market_research/jm8')),
                    ('semiconductor_research',root/'research'))},
                unrecoverable=['历史完整资产池与剔除列表','人工或AI所有试算次数','已覆盖或未保存的结果','完整事前候选生成过程'])


def walk_forward(marks, rules, folders):
    data={}
    for c in COSTS:
        days,p,g=read_marks(marks,c)
        data[c]=p,g,vol_cache(p,rules)
    reviews=e.clocks(days)
    rows=[]
    for training_start,training_end,valid_end,holdout_start,holdout_end in folders:
        ix=days.index(training_start)
        tr_end=days.index(training_end)+1
        first_valid=tr_end+5
        last_valid=days.index(valid_end)+1
        first_test=days.index(holdout_start)+5
        end=days.index(holdout_end)+1
        scores={}
        for tag,rule in rules.items():
            metrics=[]
            for c,(p,g,pre) in data.items():
                weights=pre.get((rule.lookback,rule.floor,rule.power))
                book=e.outer(days,p,g,rule,start=ix,stop=tr_end,fee_rate=COSTS[c],vol=weights,reviews=reviews)
                metrics.append(e.stats(book,days[ix:tr_end])['calmar'])
            scores[tag]=min(x if x is not None else -1e20 for x in metrics)
        shortlist=sorted(rules,key=lambda n:(-scores[n],n))[:10]
        check={}
        for tag in shortlist:
            rule=rules[tag]; metrics=[]
            for c,(p,g,pre) in data.items():
                book=e.outer(days,p,g,rule,start=first_valid,stop=last_valid,fee_rate=COSTS[c],
                             vol=pre.get((rule.lookback,rule.floor,rule.power)),reviews=reviews)
                metrics.append(e.stats(book,days[first_valid:last_valid])['calmar'])
            check[tag]=min(x if x is not None else -1e20 for x in metrics)
        pick=max(shortlist,key=check.__getitem__)
        out={}
        for tag in dict.fromkeys((pick,Z,BASE)):
            r=rules[tag];out[tag]={}
            for c,(p,g,pre) in data.items():
                book=e.outer(days,p,g,r,start=first_test,stop=end,fee_rate=COSTS[c],
                             vol=pre.get((r.lookback,r.floor,r.power)),reviews=reviews)
                out[tag][c]=e.stats(book,days[first_test:end])
        result=dict(train=[days[ix],days[tr_end-1]],validation=[days[first_valid],days[last_valid-1]],
            holdout=[days[first_test],days[end-1]],pick=pick,shortlist=shortlist,validation_scores=check,all_training_scores=scores,heldout=out)
        rows.append(result)
        print('walk',days[first_test],pick,flush=True)
    return rows


def parameter_and_concentration(marks, config):
    drifts=config['relative_parameter_perturb']
    rng=np.random.default_rng(config.get('seed',spec.SEED)+731)
    ratios=[.55]+[.55*(1+x*s) for x,s in product(drifts,(-1,1))]
    bands=[.025]+[.025*(1+x*s) for x,s in product(drifts,(-1,1))]
    cases={f'lattice_{i}_{j}':e.Rule(a,b) for i,a in enumerate(ratios) for j,b in enumerate(bands)}
    cases.update({f'joint_{i}':e.Rule(.55*rng.uniform(.7,1.3),.025*rng.uniform(.7,1.3)) for i in range(config['joint_perturbations'])})
    cases.update({f'clock_{name}':e.Rule(clock=name) for name in ('day','week','2week','2month','quarter','half','year','hold')})
    start,end=spec.SCOPE['primary']; detail={}; parameter=[]
    for c,fee in COSTS.items():
        days,p,g=read_marks(marks,c);lo,hi=indices(days,(start,end));dates=days[lo:hi]; clk=e.clocks(days)
        original=e.outer(days,p,g,start=lo,stop=hi,fee_rate=fee,reviews=clk,detail=True)
        raw=np.diff(np.log(original['nav'])); order=np.argsort(raw)[::-1]
        d={}
        for fraction in (.01,.05,.1):
            take=order[:int(np.ceil(len(raw)*fraction))]
            temp=raw.copy();temp[take]=0.
            d[str(fraction)]=dict(days=len(take),share_total_log_growth=float(sum(raw[take])/sum(raw)),
                                  removing_best_dates=e.nav_stats(100_000*np.exp(np.r_[0,temp.cumsum()]),dates),
                                  included_dates=[dates[i+1] for i in take])
        effects=[]
        for date_,signal,volume,charge in original['trades']:
            alt=e.outer(days,p,g,start=lo,stop=hi,fee_rate=fee,reviews=clk,skip={signal})
            effects.append(dict(execution=date_,signal=signal,missed_return_log=float(np.log(original['nav'][-1]/alt['nav'][-1])),cost=charge))
        detail[c]=dict(best_days=d,trade_counterfactual=sorted(effects,key=lambda r:-abs(r['missed_return_log'])))
        for n,r in cases.items():
            pbt=e.outer(days,p,g,r,start=lo,stop=hi,fee_rate=fee,reviews=clk)
            parameter.append(dict(cost_scenario=c,id=n,share=r.share,band=r.band,clock=r.clock,**e.stats(pbt,dates)))
    return parameter,detail


def bootstrap(marks, config):
    rng=np.random.default_rng(spec.SEED+833)
    results={}
    for c,fee in COSTS.items():
        dates,p,g=read_marks(marks,c);lo,hi=indices(dates,spec.SCOPE['primary']);dates=dates[lo:hi]
        returns=p[lo+1:hi]/p[lo:hi-1]-1
        exposure=g[lo+1:hi]
        stats=[]
        for length in config['bootstrap_blocks']:
            level=[]
            for _ in range(config['bootstrap_replications']):
                selected=stationary_indices(rng,len(returns),len(returns),length)
                v=np.vstack((np.ones(2),np.cumprod(1+returns[selected],axis=0)))
                gross=np.vstack((g[lo],exposure[selected]))
                cc=e.outer(dates,v,gross,fee_rate=fee)
                m=e.stats(cc,dates)
                m['loss_6m']=bool(cc['nav'][126]<cc['nav'][0]);m['loss_12m']=bool(cc['nav'][252]<cc['nav'][0]);m['loss_24m']=bool(cc['nav'][504]<cc['nav'][0])
                m['block']=length;level.append(m)
            stats.extend(level)
        results[c]=stats
    return results


def run(folder):
    orig=read_json(folder/'protocol.json'); config=orig['experimentation']
    grid=Path(orig['source_files']['grid'])
    frozen=read_json(grid/'paired_marks.json')
    continuous=read_json(folder/'continuous_independent_marks.json')
    rules=cards(read_json(grid/'protocol.json'))
    matrix,metrics,days,check=family(frozen,rules,orig['windows']['primary'],read_json(grid/'results.json'))
    names=list(rules)
    with (folder/'candidate_daily_returns.npz').open('wb') as f:
        np.savez_compressed(f,days=days,candidates=names,**matrix)
    rows=[dict(cost_scenario=c,id=n,**m) for c,group in metrics.items() for n,m in group.items()]
    csv_write(folder/'candidate_distribution.csv',rows)
    selection=dict(inventory=inventory(orig),replication=check,pbo=pbo(matrix,config['cscv_blocks'],names),
                   multiple_tests={c:multiple_tests(a,names,config['bootstrap_replications'],config['bootstrap_blocks'],spec.SEED+i) for i,(c,a) in enumerate(matrix.items())})
    selection['summary']={c:{k:summarize(r[k] for r in group.values()) for k in ('cagr','drawdown','sharpe','calmar')} for c,group in metrics.items()}
    selection['z1_percentile']={c:{k:sum(x[k]<=group[Z][k] for x in group.values())/len(group) for k in ('cagr','drawdown','sharpe','calmar')} for c,group in metrics.items()}
    selection['frontier']={c:frontier(x) for c,x in metrics.items()}
    save(folder,'selection_statistics.json',selection)
    print('selection diagnostics saved',flush=True)
    walk=walk_forward(continuous,rules,config['walk'])
    save(folder,'walk_forward.json',walk)
    parameter, concentrations=parameter_and_concentration(frozen,config)
    csv_write(folder/'parameter_sensitivity.csv',parameter)
    save(folder,'concentration.json',concentrations)
    boot=bootstrap(frozen,config)
    csv_write(folder/'bootstrap_paths.csv',[dict(cost_scenario=c,**r) for c,x in boot.items() for r in x])
    outputs={c:{str(l):{**{k:summarize(r[k] for r in rows if r['block']==l) for k in ('cagr','drawdown','calmar','cvar95')},
            **{k:float(np.mean([r[k] for r in rows if r['block']==l])) for k in ('loss_6m','loss_12m','loss_24m')}}
          for l in config['bootstrap_blocks']} for c,rows in boot.items()}
    save(folder,'bootstrap_summary.json',outputs)
    print('statistical phases complete',flush=True)


if __name__=='__main__':
    folder=Path(sys.argv[1]).resolve()
    try: run(folder)
    except Exception as exc:
        from datetime import datetime, timezone
        save(folder,f'statistics_failed_{datetime.now(timezone.utc):%Y%m%dT%H%M%S_%fZ}.json',
             dict(protocol_sha256=sha(folder/'protocol.json'),error=type(exc).__name__,detail=str(exc)))
        raise
