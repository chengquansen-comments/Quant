"""Continuous J portfolio segment audit. Holdings are marked simulated fills, not intentions."""
from .z8_j29_run_r3 import *
seg=root.with_name('z8-j28-29r2-segments_20261225')
def exposure(held):
    v=abs(held)
    total=v.sum(1);peak=v.max(1)
    active=total>1.e-9;multi=(v>1.e-9).sum(1)>1
    dist=v[active]/total[active,None]
    top=dist.max(1)
    return dict(live=sum(active),multi=sum(multi),largest=top.mean(),multi_largest=(peak[multi]/total[multi]).mean(),
        hhi=(dist**2).sum(1).mean(),share95=np.quantile(top,.95),over60=(top>.6).mean(),account=peak.mean(),
        account95=np.quantile(peak,.95),peak_coin=max(peak),crypto=total.mean(),eth=v[:,1].mean(),sol=v[:,2].mean(),hype=v[:,3].mean())
def run():
    seg.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J28-J29-segments',data_visibility=dict(source=verified(root),code=digest(Path(__file__)),common=digest(Path(gate.__file__))))
    freeze(seg,p)
    a=data(root,'metrics')
    z=dict(np.load(root/'paths.npz'));ds=z['dates'].tolist();t=ds.index(splitday)
    assert t==982 and len(ds)==1301
    ix=np.array([(date.fromisoformat(d)-date.fromisoformat(ds[0])).days for d in ds])
    idx={(q['cost'],q['key'],q['scenario']):i for i,q in enumerate(a)}
    rows=[];walk=[];details=[];sums=[];paths={}
    for i,q in enumerate(a):
        c,k,sc=q['cost'],q['key'],q['scenario'];j=idx[c,j1,sc]
        assert np.allclose(z['cal'][i,ix],z['nav'][i],rtol=1.e-11)
        for phase,l,r in [('all',0,1300),('pre',0,t),('post',t,1300)]:
            days=ds[l:r+1];sl=slice(l,r+1);ret=slice(l,r)
            y,b=z['nav'][[i,j],sl]
            ca=z['cal'][i,ix[l]:ix[r]+1]
            cb=z['cal'][j,ix[l]:ix[r]+1]
            def perf(v):return gate.engine.nav_stats(v,days)
            def diag(v):return max(1-v/np.maximum.accumulate(v))
            yr=(date.fromisoformat(days[-1])-date.fromisoformat(days[0])).days/365.25
            dd=1-ca/np.maximum.accumulate(ca);mx=np.maximum.reduceat(dd,np.flatnonzero(dd==0))
            rb=np.diff(b)/b[:-1];ry=np.diff(y)/y[:-1]
            g,f=z['gross'][[i,j],sl]
            ratio=min(g.mean(),f.mean())/max(g.mean(),f.mean())
            yy,bb=y,b
            if g.mean()>f.mean():yy=du.u.r.g.p.dyn.prior.scale(y,g,du.u.COST[c],ratio)[0]
            else:bb=du.u.r.g.p.dyn.prior.scale(b,f,du.u.COST[c],ratio)[0]
            m=perf(y);dd0=diag(cb)
            v=exposure(z['held'][i,ret]);intent=exposure(z['intent'][i,ret])
            rec=dict(key=k,cost=c,scenario=sc,phase=phase,first=days[0],last=days[-1],periods=r-l,**m,
                     daydd=max(dd),daily_calmar=m['cagr']/max(dd),runs10=sum(mx>=.10),runs20=sum(mx>=.20),days20=sum(dd>=.20),
                     underwater=du.first.risk(ca)['duration'],capture=ry[rb>0].sum()/rb[rb>0].sum(),
                     average=g.mean(),turn=z['turn'][i,ret].sum()/yr,crypto_turn=z['coin_turn'][i,ret].sum()/yr,
                     relative_end=y[-1]/y[0]/(b[-1]/b[0])-1,annual_delta=m['cagr']-perf(b)['cagr'],dd_saved=dd0-max(dd),
                     matched_ratio=ratio,matched=yy[-1]/yy[0]/(bb[-1]/bb[0])-1,matched_calmar=perf(yy)['calmar']-perf(bb)['calmar'],
                     intent_max=intent['largest'],**v)
            for width,side in product([126,252],['head','tail']):
                win=gate.windows(days,y,b,width,side=='tail')
                rec[f'w{width}{side}']=win['wins'];rec[f'joint{width}{side}']=sum(r['joint']for r in win['rows'])
                if sc=='normal'and k in probe:
                    walk.append(dict(key=k,cost=c,phase=phase,n=width,side=side,**{name:val for name,val in win.items()if name!='rows'}))
            pnl=np.column_stack([z['coinp'][i,ret],z['legs'][i,ret,1:]])/y[:-1,None]
            np.testing.assert_allclose(pnl.sum(1),ry,atol=1.e-10)
            rec.update({'rc_'+k0:h for k0,h in math20.realized(pnl).items()})
            rec.update(vmult=z['vratio'][i,ret].mean(),cut_days=sum(z['intent'][i,ret,2]<z['intent'][j,ret,2]-1.e-9),vnet=z['legs'][i,ret,1].sum(),peak_to_t20=sum(1 for a0 in mx if a0>.20))
            rows.append(rec)
            if sc!='normal':continue
            # Intersect the original, frozen episode edges with each phase. Never count both pieces as independent.
            d=np.log(y/b);events={}
            for left,right in groups():
                l0=max(l,left);r0=min(r,right)
                if l0>=r0:continue
                events[ds[l0]]=d[r0-l]-d[l0-l]
            assert abs(sum(events.values())-d[-1]+d[0])<1.e-8
            sums.append(dict(key=k,cost=c,phase=phase,blocks=len(events),**gate.concentration(events)))
        if sc=='normal':
            for year in sorted({v[:4]for v in ds[1:]}):
                ids=[i0 for i0,d in enumerate(ds[1:]) if d[:4]==year]
                l,r=ids[0],ids[-1]+1
                y,b=z['nav'][[i,j],l:r+1]
                details.append(dict(key=k,cost=c,year=year,total=y[-1]/y[0]-1,rel=y[-1]/y[0]/(b[-1]/b[0])-1,**exposure(z['held'][i,l:r])))
    rowsave(seg,'segments.csv',rows);rowsave(seg,'windows.csv',walk)
    rowsave(seg,'years.csv',details);rowsave(seg,'events.csv',sums)
    blocks={}
    for c in cost:
        mat=np.stack([z['nav'][idx[c,k,'normal']] for k in family],1)
        blocks[c]=np.diff(mat,axis=0)/mat[:-1]
    split={part:{str(n):gate.audit.pbo({c:blocks[c][l:r]for c in cost},n,family)for n in [6,8]}for part,l,r in [('pre',0,t),('post',t,1300)]}
    finish(seg,du.u.r.clean(dict(segments=len(rows),phasePBO=split,forward=0)));print(verified(seg))
if __name__=='__main__':run()
