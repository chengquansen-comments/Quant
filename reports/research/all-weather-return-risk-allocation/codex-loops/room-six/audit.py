"""复核年度筛选、混合目标、超额与压力口径。读取 CSV，未重跑或重选策略。"""
import numpy as np,pandas as pd,hashlib,json,argparse
from pathlib import Path
from datetime import date
here=Path(__file__).resolve().parent
def read(q):return pd.read_csv(q,float_precision='round_trip')
def risk(x,dt):
    nav=np.r_[1.,np.cumprod(1+x)]
    years=((date.fromisoformat(dt[-1])-date.fromisoformat(dt[0])).days+1)/365.2425
    return nav[-1]**(1/years)-1,(1-nav/np.maximum.accumulate(nav)).max(),-np.sort(x)[:int(np.ceil(.05*len(x)))].mean()
def audit(e):
    for f,h in json.loads((here/'freeze.json').read_text()).items():assert hashlib.sha256((here/f).read_bytes()).hexdigest()==h
    d=read(e/'returns.csv.gz');g=read(e/'training_returns.csv.gz')
    dates=d.date.to_numpy()
    np.testing.assert_array_equal(dates,g.date)
    annual=read(e/'annual.csv');version=read(here/'training_versions.csv')
    obs=read(e/'admission.csv');grid=read(e/'training.csv')
    count=0
    for row in annual.itertuples():
        y=row.year
        if y<2014:assert row.key=='FIRST';continue
        clock=(dates>=str(y-5))&(dates<str(y))
        scores={}
        for k in list(version.key)+list('ABCDEF'):
            mod=k in 'ABCDEF';v=d if mod else g
            ok=True;ins=[]
            for m in ('regular','high'):
                c,dd,tail=risk(v[k+'_'+m].values[clock],dates[clock])
                gate=k in ['E','F']
                b,base,bad=risk(d[('WALK'if gate else 'FIRST')+'_'+m].values[clock],dates[clock])
                ins.append(c-b)
                if gate:ok &= c-b>=-.003 and dd<=base+1.e-12 and tail<=bad+1e-12
                else:ok &= c-b>1.e-12 and dd<=.1524 and tail<=.0125856
            if mod:
                stored=obs[(obs.year==y)&(obs.key==k)].iloc[0]
                assert bool(stored.keep)==bool(ok)
            else:
                saved=grid[(grid.year==y)&(grid.key==k)].iloc[0]
                assert abs(saved.score-min(ins))<1.e-10
                assert ok==bool(saved.eligible and saved.score>0)
                if ok:scores[k]=min(ins)
            count+=1
        pick=max(scores,key=scores.get) if scores else 'FIRST'
        if pick!=row.key:assert abs(scores[pick]-scores[row.key])<1.e-10
    target=read(e/'targets.csv')
    assets=['SPY','TLT','IEF','GLD','DBC','QQQ','BIL']
    assert (target.BIL+target.DBC-target.raw_DBC).min()>-1e-8
    S=np.array([[-20,5,2.5,-10,-15,-20,0],[-15,-20,-10,-10,5,-15,0],[-10,-15,-7.5,5,15,-10,0],[-15,-10,-5,-10,-10,-15,0]])*.01
    assert (-target[target.key=='F'][assets].values@S.T).max()<=.12000001
    assert (-target[target.key=='F-LIMIT'][assets].values@S.T).max()<=.15240001
    q=read(e/'bond.csv')
    assert (q.duration_before-q.duration_after).abs().max()<1e-10
    assert (q.vol_after<=q.vol_before*1.05+1e-10).all()
    for k in (0,1):
        x=q[(q.strict==k)&(q.actual>0)]
        assert (x.hedge_after>=x.hedge_before*(.90 if not k else 1.)-1.e-10).all()
    assert target[target.key=='E'].vol.max()<=.1000001 and target[target.key=='E']['tail'].max()<=.01258561
    print('PASS',count,'annual tests,',len(q),'bond allocations, shocks and exposure.')
if __name__=='__main__':
    c=argparse.ArgumentParser();c.add_argument('--out',type=Path,default=here/'evidence')
    audit(c.parse_args().out)

