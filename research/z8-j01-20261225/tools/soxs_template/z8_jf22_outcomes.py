"""JF22 fire & JF23 metal: conditional price outcomes and existing sleeve contributions."""
from .z8_jf21_efficiency import *
from collections import defaultdict
def arrays():
    with np.load(study/'inputs.npz')as z:return dict(z)
def samples(z,key,n,g,m,h):
    y=z[f'{m}_{n}_{g}'][key]
    for q in states:
        mask=(y==q)
        start=np.flatnonzero(mask&~np.r_[False,mask[:-1]])
        last=-1
        for i in start:
            if i<last or i+h>len(y)-1 or i<982<i+h:continue
            last=i+h;yield int(i),q
def group(z,n,g,m,h):
    out=[]
    for j,a in enumerate(assets):
        for i,q in samples(z,j,n,g,m,h):
            log=z['log'][j,i:i+h+1]
            path=np.expm1(log-log[0])
            out.append((j,i,q,float(path[-1]),float(min(path)),float(max(path))))
    return out
def bydate(cases,q,l,h,selection):
    r=defaultdict(list)
    for j,t,s,*vals in cases:
        if j in selection and l<=t<h and s==q:r[t].append(vals)
    return {d:np.mean(v,axis=0) for d,v in sorted(r.items())}
def summary(r):
    info=dict(count=len(r),mean=None,median=None,positive=None,negative=None,win=None,payoff=None,low=None,high=None,tail=None,exlargest=None)
    if r:
        v=np.stack(list(r.values()));z=v[:,0];w=z[z>0];loss=-z[z<0]
        info.update(mean=z.mean(),median=np.median(z),positive=len(w),negative=len(loss),win=len(w)/len(z),
          payoff=w.mean()/loss.mean()if len(w)and len(loss)else None,low=v[:,1].mean(),high=v[:,2].mean(),
          tail=np.sort(z)[:int(np.ceil(.05*len(z)))].mean(),exlargest=np.delete(z,np.argmax(abs(z))).mean()if len(z)>1 else None)
    return info
def reference(ds):
    ans={}
    meta=jd.data(jd.runpath,'metrics')
    with np.load(jd.runpath/'paths.npz')as z:
        assert ds==z['dates'].tolist()
        pnl=z['coinp'];B=z['book']
        for c in cost:
            with np.load(jd.inp/(c+'.npz'))as data:
                cfg=data['keys'].tolist()
                assert ds==data['dates'].tolist()
                for k in (j1,up):
                    i=next(i for i,v in enumerate(meta)if(v['cost'],v['key'],v['scenario'])==(c,k,'normal'))
                    w=data['dyn25'][cfg.index(k)]
                    np.testing.assert_allclose(pnl[i].sum(1),B[i,:,1],atol=1.e-7)
                    ans[c,k]=np.c_[pnl[i],B[i,:,2]]/75000,np.c_[w[:,:4],np.abs(w[:,4:]).sum(1)]
    return ans
def run():
    events.mkdir(exist_ok=True)
    p=read_json(study/'protocol.json')
    p.update(strategy_id='Z8.JF22-23-outcomes',data_visibility=dict(parent=verified(study),basis=verified(jd.runpath),weights=verified(jd.inp),code=digest(Path(__file__))))
    freeze(events,p)
    z=arrays();ds=z['dates'].tolist();ref=reference(ds)
    stats=[];raw=[];money=[];labels=[]
    selections={a:[i]for i,a in enumerate(assets)}|{'basket':range(4),'legacy':range(3)}
    for n,g in sizes0:
        for m in modes:
            for step in horizons:
                cases=group(z,n,g,m,step)
                if (n,g,m)==(21,5,'strict'):
                    for j,t,s,y,low,high in cases:
                        row=dict(index=t,asset=assets[j],day=ds[t],cut=z['cut'][j,t],end=ds[t+step],phase='pre'if t<982 else 'post',
                            state=s,kind=states[s],horizon=step,ret=y,low=low,high=high)
                        raw.append(row)
                    for q in states:
                        for scope,subset in [('basket',range(4)),('proxy',[4])]:
                            for t,values in bydate(cases,q,0,1300,subset).items():
                                labels.append(dict(scope=scope,index=t,day=ds[t],end=ds[t+step],state=q,kind=states[q],horizon=step,ret=values[0],low=values[1],high=values[2]))
                    if step in [5,21]:
                        for (c,k),(pnl,w) in ref.items():
                            for name,subset in [('basket',range(4)),('proxy',[4])]:
                                for ph,l,h in spans:
                                    for q in states:
                                        for eligible in [False,True]:
                                            selected=[(j,t)for j,t,s,*_ in cases if j in subset and s==q and l<=t<h and (not eligible or w[t,j]>1.e-10)]
                                            dd=defaultdict(float)
                                            for j,t in selected:dd[t]+=float(pnl[t:t+step,j].sum())
                                            v=np.array(list(dd.values()))
                                            money.append(dict(cost=c,baseline=k,scope=name,phase=ph,kind=states[q],state=q,horizon=step,positive_target=int(eligible),legs=len(selected),dates=len(v),mean=v.mean()if len(v)else None,median=np.median(v)if len(v)else None,win=np.mean(v>1.e-10)if len(v)else None,flat=sum(abs(v)<1.e-10)))
                for name,subset in selections.items():
                    if m!='strict' and name not in ('basket','SOXX-SMH'):continue
                    for ph,l,h in spans:
                        for q in states:
                            a=bydate(cases,q,l,h,subset)
                            stats.append(dict(scope=name,n=n,g=g,mode=m,horizon=step,phase=ph,state=q,kind=states[q],**summary(a)))
    for n,r in [('summary',stats),('episodes',raw),('cohorts',labels),('contributions',money)]:rowsave(events,n+'.csv',r)
    finish(events,dict(rows=len(stats),labels=len(raw),forward=0));print(verified(events))
if __name__=='__main__':run()
