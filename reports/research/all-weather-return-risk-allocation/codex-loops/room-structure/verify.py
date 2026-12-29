"""不导入策略引擎，独立核对成交和走步选择，生成资金分工与归因。"""
from pathlib import Path
import pandas as pd,numpy as np
import argparse,hashlib,json
from datetime import date
root=Path(__file__).resolve().parent
def read(p):return pd.read_csv(p,float_precision='round_trip')
def same(a,b,tol=1e-8):np.testing.assert_allclose(a,b,atol=tol,rtol=0)
def calc(r,days):
    v=np.r_[1.,(1+r).cumprod()]
    year=((date.fromisoformat(days[-1])-date.fromisoformat(days[0])).days+1)/365.2425
    return np.array([v[-1]**(1/year)-1,(1-v/np.maximum.accumulate(v)).max(),-np.sort(r)[:int(np.ceil(len(r)/20))].mean()])
def verify(out):
    for file,h in json.loads((root/'freeze.json').read_text()).items():
        assert hashlib.sha256((root/file).read_bytes()).hexdigest()==h
    prices=read(root/'parent/engine/data/etf_prices.csv')
    sy='SPY TLT IEF GLD DBC QQQ BIL'.split()
    op=prices[['open_'+s for s in sy]].values;cl=prices[['close_'+s for s in sy]].values
    di=prices.date.to_list()
    d=read(out/'nav.csv');days=d.date.to_numpy();n=len(days);assert n==4654
    ids=read(root/'versions.csv').key.to_list()
    assert list(d.columns[1:])==ids
    sz=len(ids);t0=di.index(days[0])
    assert di[t0:]==list(days)
    gap=op[t0:]/cl[t0-1:-1];day=cl[t0:]/op[t0:]
    led=read(out/'ledger.csv.gz');o=read(out/'orders.csv.gz')
    tg=read(out/'targets.csv');results=read(out/'results.csv')
    ref=read(root/'anchor_returns.csv');streams=read(out/'returns.csv.gz')
    same(ref.drop(columns='date').values,streams[ref.columns[1:]].values,1.e-10)
    qual=read(root/'anchors.csv')
    limits=qual[qual.key=='FULL'].limit.to_numpy()
    dates0=qual[qual.key=='FULL'].signal.to_list()
    m=np.array([di.index(z)for z in dates0])
    C=[];R=cl[1:]/cl[:-1]-1
    for j in m:
        a=np.cov(R[j-210:j].T);C.append(.75*a+.25*np.diag(a.diagonal()))
    C=np.array(C)
    dd=read(out/'design.csv')
    h=dd[dd.key=='V-PAIR']
    same(h.bond_sd_before,h.bond_sd_after,1.e-10)
    holding={};mx=0;pool=[]
    totperiod=((date.fromisoformat(days[-1])-date.fromisoformat(days[0])).days+1)/365.2425
    segs={'全期':np.ones(n,bool),'2008–2013':days<'2014','2014–2021':(days>='2014')&(days<'2022'),'2022起':days>='2022'}
    for k in ids:
        t=tg[tg.key==k];holding[k]=t[sy].values
        assert t.signal.tolist()==dates0
        same(t.limit,limits)
        q=t[sy].to_numpy();raw=q*np.einsum('ijk,ik->ij',C,q)
        rc=raw[:,[0,5]].sum(1)/raw[:,:6].sum(1)
        same(rc,t.stock_rc)
        assert max(rc-limits)<2.e-9 and np.min(q)>-1e-9 and max(q[:,0]+q[:,5])<.65000001
        assert max(q[:,1]+q[:,2])<.65000001 and max(q[:,3])<.30000001 and t.raw_DBC.max()<.30000001
        assert (t.BIL+t.DBC-t.raw_DBC).min()>-1e-9
        same(q.sum(1),1)
        tx=o[o.key==k]
        assert tx.execution.is_unique and list(tx.signal.map(dict(zip(di[:-1],di[1:]))))==tx.execution.tolist()
        same(tx[sy].sum(axis=1),0,1.e-6)
        same(tx[sy].abs().sum(axis=1)*.001,tx.fee)
        same(tx.loc[tx.monthly==0,['SPY','TLT','IEF','GLD','QQQ']].values,0)
        assert tx[tx.monthly==1].signal.to_list()==dates0
        a=led[led.key==k];assert a.date.to_list()==list(days)
        x=tx.set_index('execution').reindex(days).fillna(0.)
        before=np.vstack([np.eye(7)[-1]*1e5,a[sy].to_numpy()[:-1]*a.nav.to_numpy()[:-1,None]])
        before_open=before*gap
        after=before_open+x[sy].values
        after[:,-1]-=x.fee.values
        assert after.min()>-1.e-6
        end=after*day
        same(a[sy].values,end/end.sum(1)[:,None])
        pnl=before_open-before+end-after
        same(pnl,a[['pnl_'+s for s in sy]].values,1.e-6)
        value=1e5+np.cumsum(pnl.sum(1)-x.fee.values)
        same(d[k],value,1.e-5)
        mx=max(mx,abs(value-d[k].values).max())
        signal_before=m-t0+1
        target=q[:,:6]*before[signal_before].sum(1)[:,None]*gap[signal_before,:6]
        wanted=target-before_open[signal_before,:6]
        fill=x[sy[:6]].values[signal_before]
        same(wanted.clip(max=0),fill.clip(max=0),1.e-6)
        pos=np.maximum(wanted,0);sc=np.divide(fill.clip(min=0).sum(1),pos.sum(1),out=np.ones(len(m)),where=pos.sum(1)>1.e-7)
        assert max(sc)<1+1.e-5
        same(pos*sc[:,None],np.maximum(fill,0),1.e-6)
        for row in results[results.key==k].itertuples():
            use=days>='2014' if row.window=='since2014' else np.ones(n,bool)
            r=streams[k+'_'+row.mode].values
            same(calc(r[use],days[use]),[row.cagr,row.max_drawdown,row.daily_es95],1.e-10)
        for period,mask in segs.items():
            w=a[sy].values[mask].mean(0)
            cash=streams[k+'_regular'].to_numpy()[mask]
            metrics=calc(cash,days[mask])
            pool.append(dict(key=k,period=period,**dict(zip(sy,w)),stock=w[0]+w[5],bonds=w[1]+w[2],gold_commodity=w[3]+w[4],cagr=metrics[0],dd=metrics[1],es=metrics[2]))
    audit=[]
    S=read(out/'selection.csv')
    for row in S.itertuples():
        choice='FIRST';best=0.
        if row.year>=2014:
            idx=(days>=str(row.year-5))&(days<str(row.year))
            for k in ['V-PAIR','H-PAIR','ADD-TAIL','PAIR','JOINT','GUARD','JOINT-G','HEDGE-G']:
                ok=True;diff=[]
                for mode in ('regular','high'):
                    gain,dd0,es=calc(streams[k+'_'+mode].values[idx],days[idx])
                    ok &= dd0<=.1524 and es<=.0125856
                    diff.append(gain-calc(streams['FIRST_'+mode].values[idx],days[idx])[0])
                if ok and min(diff)>best:choice=k;best=min(diff)
        assert choice==row.selected
        q=days[m+1-t0].astype('U4')==str(row.year)
        same(holding['WALK'][q],holding[choice][q])
        mask=days.astype('U4')==str(row.year)
        yy=np.log1p(streams['WALK_regular'].values[mask])
        audit.append(dict(year=row.year,selected=choice,log_vs_full=yy.sum()-np.log1p(streams['FULL_regular'].values[mask]).sum(),log_vs_first=yy.sum()-np.log1p(streams['FIRST_regular'].values[mask]).sum(),sessions=int(mask.sum())))
    return pool,audit,dict(accounts=sz,days=n,account_days=n*sz,orders=len(o),targets=len(tg),scenarios=len(results),max_nav_error=float(mx),selection_checked=len(audit))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=root/'evidence')
    p.add_argument('--save',action='store_true')
    args=p.parse_args();pool,audit,meta=verify(args.out)
    if args.save:
        for name,q in [('portfolio',pool),('selection_audit',audit)]:
            pd.DataFrame(q).to_csv(args.out/(name+'.csv'),encoding='utf-8-sig',index=False)
        (args.out/'verified.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
    print('PASS',meta)

