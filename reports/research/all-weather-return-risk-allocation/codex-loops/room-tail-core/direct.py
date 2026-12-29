"""探索性补充。只复用冻结的主试验目标。"""
import core_study as c
import numpy as np,pandas as pd,hashlib,json,argparse
from pathlib import Path
def run(out,source):
    a=c.a;out.mkdir(parents=True,exist_ok=True);c.initialize()
    refs=json.loads((c.root/'direct_freeze.json').read_text())
    for n,h in refs.items():
        path=source/Path(n).name if n.startswith('evidence/') else c.root/n
        assert hashlib.sha256(path.read_bytes()).hexdigest()==h,n
    tg=pd.read_csv(source/'targets.csv',float_precision='round_trip')
    full=pd.read_csv(source/'returns.csv.gz',float_precision='round_trip')
    versions=c.read('direct_versions.csv').set_index('key')
    results=[];nav={'date':a.dates};annual=[];levels=[];book=[];orders=[]
    for g,base in [('OLD','WALK'),('H','H-ROLL'),('M','M-ROLL')]:
        orig=tg[tg.key==base][c.sy+['raw_DBC','stock_rc','limit']].values
        add=[];trial={};chosen={};size=[]
        for i,b in enumerate(orig):
            risk=b[:7];weight=b[0]+b[5];cash=max(0.,min(.65-weight,1.-b[:4].sum()-b[5]-b[7]))
            delta=np.zeros(7);delta[[0,5]]=b[[0,5]]/weight*cash;delta[6]=-cash
            def admissible(x):
                w=risk+delta*x
                return a.rc(w,c.cov[i])<=b[9]+2.e-10 and c.es(c.view[i]@w)<=c.bound+1e-12
            f=c.fit(admissible) if admissible(0.) else 0.
            w=risk+delta*f;qty=f*cash
            assert w[6]+w[4]>=b[7]-1e-8 and w.min()>=-1e-9 and a.rc(w,c.cov[i])<=b[9]+2e-9
            if qty>1e-9:assert c.es(c.view[i]@w)<=c.bound+2.e-10
            add.append(np.r_[w,b[7],a.rc(w,c.cov[i]),b[9]])
            size.append(qty)
        for method in ['FILL','GATE']:
            k=g+'-'+method;normal={}
            if method=='GATE':
                for y in np.unique(a.yearmap):
                    ok=bool(y>=2014);obs={}
                    if ok:
                        t=(a.yr>=y-5)&(a.yr<y)
                        for m in ['regular','high']:
                            v=a.risk(trial[m],t)
                            gain=v['cagr']-max(a.risk(full[h+'_'+m].values,t)['cagr']for h in ['WALK',base])
                            ok=bool(ok and v['max_drawdown']<=c.ddcap and v['daily_es95']<=c.bound and gain>1.e-12)
                            obs.update({m+'_advantage':gain,m+'_dd':v['max_drawdown'],m+'_es':v['daily_es95']})
                    chosen[y]=ok;annual.append(dict(key=k,year=y,enable=ok,**obs))
            w=np.stack([u if method=='FILL' or chosen[a.yearmap[i]] else orig[i]for i,u in enumerate(add)])
            for i,r in enumerate(w):
                levels.append(dict(key=k,signal=c.dates[i],stock_capacity=size[i],stock_used=r[0]+r[5]-orig[i,0]-orig[i,5],**dict(zip(c.sy,r)),raw_DBC=r[7],stock_rc=r[8],limit=r[9]))
            for m,fee in a.costs.items():
                rows,o,error=a.replay(w,m,normal)
                ret=a.changes(rows)
                if method=='FILL':trial[m]=ret
                if m=='regular':
                    nav[k]=rows[:,0]
                    orders.extend([[k]+i for i in o])
                    book.append(pd.DataFrame(rows,columns=['nav','turnover','fee']+c.sy+['pnl_'+s for s in c.sy]).assign(key=k,date=a.dates))
                    ref={t:(w[i,:6],w[i,7]) for i,t in enumerate(a.marks)}
                    old,_,_=a.core.replay('fund',ref,a.start,a.days,a.op,a.cl,a.guard)
                    assert abs(rows[:,0]-[i['nav']for i in old]).max()<1.e-5
                v=a.risk(ret,a.win['全期'])
                results.append(dict(key=k,version=versions.loc[k,'version'],underlying=base,mode=m,**v,avg_stock=rows[:,[3,8]].sum(1).mean(),BIL=rows[:,9].mean(),vs_base=v['cagr']-a.risk(full[base+'_'+m].values,a.win['全期'])['cagr'],vs_walk=v['cagr']-a.risk(full['WALK_'+m].values,a.win['全期'])['cagr']))
    for name,rows in [('annual',annual),('targets',levels),('results',results),('nav',nav),('orders',pd.DataFrame(orders,columns=['key','signal','execution','monthly','turnover_usd','fee']+c.sy))]:
        pd.DataFrame(rows).to_csv(out/(name+'.csv'),index=False)
    pd.concat(book).to_csv(out/'ledger.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    print(pd.DataFrame(results).query('mode=="regular"')[['key','cagr','max_drawdown','daily_es95','avg_stock','vs_walk']].to_string(index=False))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=c.root/'replay_direct');p.add_argument('--source',type=Path,default=c.root/'evidence')
    t=p.parse_args()
    run(t.out,t.source)

