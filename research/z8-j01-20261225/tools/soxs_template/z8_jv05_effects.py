"""Matched interval diagnostics on frozen JV05-12 execution paths. No new trading decisions."""
from .z8_jv05_run import *
effects=root.with_name('z8-jv12-effects_20261226')
def run():
    effects.mkdir(exist_ok=True)
    p=read_json(runpath/'protocol.json')
    p.update(strategy_id='Z8.JV12-decomposition',data_visibility=dict(paths=verified(runpath),signals=verified(inp),script=digest(Path(__file__))),
        scoring='事后归因，不择优。各实际日期对照原JV01上行调拨间隔，连乘精确还原全期。JV08按原日期单次、原日期分步、新日期单次、新日期分步，拆分日期和分步及交互。收益比较用复合指数，现金差、持仓、费用和分段另列。')
    freeze(effects,p)
    z=dict(np.load(runpath/'paths.npz'));ds=z['dates'].tolist()
    ix={(r['cost'],r['key']):i for i,r in enumerate(data(runpath,'metrics')) if r['scenario']=='normal'}
    rows=[];terms=[];phase=[];contrast=[];windows=[]
    for c in cost:
        sig=data(inp,'transfers')
        marks=[0]+[ds.index(q['day'])for q in sig if q['cost']==c and q['key']==up]+[len(ds)-1]
        assert len(marks)==7
        V=lambda k:z['nav'][ix[c,k]]
        B=lambda k:z['book'][ix[c,k]]
        for k in primary:
            gaps=np.diff(np.log(V(k)/V(up)))
            for l,r in zip(marks,marks[1:]):
                d=(B(k)-B(up))[l:r]
                terms.append(dict(key=k,cost=c,start=ds[l],end=ds[r],log=gaps[l:r].sum(),relative=np.expm1(gaps[l:r].sum()),
                    cash=d[:,0].sum(),crypto=d[:,1].sum(),v7=d[:,2].sum(),third=d[:,3].sum()))
            assert abs(np.expm1(sum(q['log']for q in terms if q['key']==k and q['cost']==c))-(V(k)[-1]/V(up)[-1]-1))<1.e-9
        for name,l,h in spans:
            sl=slice(l,h);gain=lambda k:V(k)[h]/V(k)[l]
            d1,d2,both=[np.log(gain(k)/gain(up))for k in [*attr,focus]]
            rows.append(dict(cost=c,phase=name,fixed_stage=np.expm1(d1),date_only=np.expm1(d2),combined=np.expm1(both),
                stage_log=d1,calendar_log=d2,interaction_log=both-d1-d2))
            for k,ref in [(k,r)for k in primary for r in controls]+[(primary[4],primary[0]),(primary[7],primary[1]),(primary[6],focus),(primary[5],primary[7]),(primary[4],focus),(primary[7],focus)]:
                x,y=B(k)[sl],B(ref)[sl];delta=x-y
                cs=z['coinp'][ix[c,k],sl]-z['coinp'][ix[c,ref],sl]
                np.testing.assert_allclose(cs.sum(1),delta[:,1],atol=1.e-7)
                phase.append(dict(key=k,ref=ref,phase=name,cost=c,relative=gain(k)/gain(ref)-1,capital=delta[:,4].mean()/size,
                    cash=delta[:,0].sum(),crypto=delta[:,1].sum(),v7=delta[:,2].sum(),third=delta[:,3].sum(),**dict(zip(coins,cs.sum(0))),
                    up=delta[y[:,0]>0,0].sum(),down=delta[y[:,0]<0,0].sum(),fees=delta[:,14].sum(),fund=delta[:,15].sum()))
                if ref not in controls:continue
                for n,tail in product([126,252],[False,True]):
                    low=l+(h-l)%n if tail else l
                    for i in range(low,h-n+1,n):
                        a,b=[gate.engine.nav_stats(V(v)[i:i+n+1],ds[i:i+n+1])for v in [k,ref]]
                        windows.append(dict(key=k,ref=ref,cost=c,phase=name,n=n,tail=tail,first=ds[i],last=ds[i+n],calmar=a['calmar']-b['calmar'],
                            both=int(a['total']>=b['total']and a['drawdown']<b['drawdown']),relative=(1+a['total'])/(1+b['total'])-1))
            for k in probe:
                q=B(k)[sl]
                m=V(k)[l:h+1];r=V(up)[l:h+1];g=q[:,8]/size;f=B(up)[sl,8]/size
                ratio=min(g.mean(),f.mean())/max(g.mean(),f.mean())
                if g.mean()>f.mean():m=du.u.r.g.p.dyn.prior.scale(m,np.r_[g[0],g],du.u.COST[c],ratio)[0]
                else:r=du.u.r.g.p.dyn.prior.scale(r,np.r_[f[0],f],du.u.COST[c],ratio)[0]
                contrast.append(dict(key=k,cost=c,phase=name,matched_up=(m[-1]/m[0])/(r[-1]/r[0])-1,exposure=q[:,8].mean()/size))
    for file,data0 in [('periods',terms),('timing',rows),('pair',phase),('windows',windows),('exposure',contrast)]:rowsave(effects,file+'.csv',data0)
    finish(effects,dict(count=len(phase),forward=0));print(verified(effects))
if __name__=='__main__':run()
