"""AW-RR RR-2C isolated research replay and frozen benchmark verification."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from tools.market import all_weather_awdr as dr, all_weather_rr2b as prev
from tools.market.all_weather_stage1r import js, sha

OUT = prev.OUT.parent / 'rr-2c'
BASE = ('A0','A6','RB40','RB55','RB60','QQQ','SPY','TREND55','BAL50','EQ-C55','B',*prev.MAIN)


def save(path, frame):
    path.parent.mkdir(parents=True,exist_ok=True)
    options = {'method':'gzip','mtime':0,'compresslevel':4} if path.suffix=='.gz' else None
    frame.to_csv(path,index=False,compression=options,float_format='%.15g',lineterminator='\n')


def context():
    m, base, guard = dr.x2.load_frozen()
    books, flags, _ = dr.make_books(m,base,guard)
    parent=books['RB40']
    features=prev.features(m,{t:w*np.array([1,1,1,1,.5 if guard[t] else 1,1]) for t,w in parent.items()})
    return m,books,flags,guard,features


def replay(out, m, route, book, guard, group, features, modes=dr.MODES):
    path=out/'paths'
    monthly=[]
    for t, weight in book.items():
        w=weight.copy()
        w[4]*=.5 if guard[t] else 1.
        w=prev.collapse(w)
        row=features[t]
        risk=prev.euler(w,row['cov'])[0] if w[:-1].sum()>1e-8 else 0.
        if group in ('feasibility','joint','matched'):
            assert weight.min()>=-2e-9 and weight.sum()<=1.+2e-8,(route,t,weight)
            assert (np.bincount(dr.GROUPS,weights=weight)<=dr.ROUTE_CAPS+2e-8).all(),(route,t,weight)
            assert risk<=max(.55,row['euler'][0])+2e-6,(route,t,risk)
        monthly.append(dict(date=m.dates[t],computed_equity_share=risk,risk=np.sqrt(w@row['cov']@w),
               parent_risk=row['sigma'],**dict(zip(prev.SLEEVES,w,strict=True))))
    save(path/(route+'-targets.csv'),pd.DataFrame(monthly))
    results=[]
    executions=[]
    for bps in dr.COSTS:
        paths=prev.run_route(m,route,book,guard,bps,modes)
        for (_,_,mode),(f,orders,residual) in paths.items():
            assert residual<1e-7
            results.append(f.assign(mode=mode,bps=bps))
            executions.append(orders.assign(mode=mode,bps=bps))
    save(path/(route+'.csv.gz'),pd.concat(results,ignore_index=True))
    save(path/(route+'-orders.csv.gz'),pd.concat(executions,ignore_index=True))


def anchors(out,m,books,flags,guard,features):
    archived=prev.OUT
    frozen=json.loads((archived/'manifest.sha256.json').read_text('utf8'))['files']
    for n in ('monthly_budget_targets.csv','frozen_def_cond.csv.gz','strategy_comparison.csv','baseline_reproduction.json'):
        assert sha(archived/n)==frozen[n],n
    receipts=[]
    for key in BASE:
        if key=='B':
            b=pd.read_csv(archived/'frozen_def_cond.csv.gz',float_precision='round_trip')
            rows=[]
            for (bps,mode),f in b.groupby(['bps','mode']):
                p,error=prev.restore_archived_account(m,f)
                rows.append(p.assign(bps=bps,mode=mode))
            save(out/'paths/B.csv.gz',pd.concat(rows,ignore_index=True))
        elif key in prev.MAIN:
            rows=pd.read_csv(archived/'monthly_budget_targets.csv',float_precision='round_trip').query('route==@key')
            book={}
            for r in rows.itertuples():
                t=m.dates.index(r.date)
                if r.status!='EXECUTABLE':
                    book[t]=books['RB40'][t]
                    continue
                w=np.array([getattr(r,'w_C_'+a) for a in prev.SLEEVES[:-1]])
                w[4]*=2. if guard[t] else 1.
                book[t]=dr.x1.expand(w,[.5,.5])
            replay(out,m,key,book,guard,'prior',features)
        else:
            replay(out,m,key,books[key],flags[key],'prior',features)
        f=pd.read_csv(out/'paths'/(key+'.csv.gz'),usecols=['date','nav','bps','mode'])
        source=archived/'strategy_comparison.csv' if key in ('A0','RB40','RB55','RB60','B',*prev.MAIN,'SPY') else dr.REPORT/'strategy_comparison.csv'
        previous=pd.read_csv(source).query('window=="全期"')
        original='A' if key=='RB40' else key
        for (bps,mode),p in f.groupby(['bps','mode']):
            q=previous.query('route==@original and bps==@bps and mode==@mode').iloc[0]
            nav=np.r_[100000.,p.nav]
            cagr=(nav[-1]/nav[0])**(365.2425/((pd.Timestamp(p.date.iloc[-1])-pd.Timestamp(p.date.iloc[0])).days+1))-1.
            err=max(abs(cagr-q.cagr),abs((1.-nav/np.maximum.accumulate(nav)).max()-q.max_drawdown))
            assert len(p)==4654 and err<1e-11,(key,err)
            receipts.append(dict(route=key,bps=bps,mode=mode,max_metric_error=err))
    save(out/'anchor_checks.csv',pd.DataFrame(receipts))
    js(out/'prior_routes.json',list(BASE))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',choices=['base','feasibility','joint','oracle','analyze'])
    parser.add_argument('--out',type=Path,default=OUT)
    arg=parser.parse_args()
    out=arg.out
    out.mkdir(parents=True,exist_ok=True)
    m,books,flags,guard,features=context()
    if arg.stage=='base':
        anchors(out,m,books,flags,guard,features)
    elif arg.stage=='oracle':
        from tools.market.all_weather_rr2c_oracle import run
        run(m,books['RB40'],guard,features,out)
    elif arg.stage=='analyze':
        from tools.market.all_weather_rr2c_results import analyze
        analyze(out,m,books,guard,features)
    else:
        if arg.stage=='feasibility':
            from tools.market.all_weather_rr2c_feasibility import build
        else:
            from tools.market.all_weather_rr2c_joint import build
        candidates=build(m,books['RB40'],guard,features,out)
        js(out/(arg.stage+'_routes.json'),list(candidates))
        for key,book in candidates.items():
            replay(out,m,key,book,guard,arg.stage,features)
            print(key,flush=True)


if __name__=='__main__':
    main()
