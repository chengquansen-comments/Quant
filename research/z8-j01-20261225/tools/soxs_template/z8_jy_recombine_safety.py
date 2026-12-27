"""Reconcile five-element tables and count post-selection checks in the trial family."""
from .z8_jy_recombine_guard import *
A33=loc28('safety')
bundles28=[P,S3,S2,Z,M28,L28,K,D33]
def run():
    start(A33,'safety',dict(sources={s.name:verified(s)for s in bundles28},method='并入三个后验新增限制，独立列示。统计新增日期的实际压力、当时双核压力加权仓龄和敞口，以及审批、收盘差异。前三段归因仅扣账面差。单移和复合延迟分别列示。原生94期不够验收。'))
    met=[];events=[];rbrows=[];risk=[];ret={};gates=[];cash=[];rawlist=[]
    ds=np.load(study/'clock.npz')['dates'].tolist()
    for c in cost:
        paths={k:read28(c,k)['nav']for k in cfg28}
        for q in data(Z,'index'):
            if q['cost']==c and q['case']!='single':paths[q['key']+'-'+q['case']]=np.load(Z/q['file'])['nav']
        for r in data(D33,'index'):
            if r['cost']!=c:continue
            k=r['key'];s=r['case'];x=dict(np.load(D33/r['file']));j0=comp28(c,'J01',s);parent=comp28(c,'JY31D',s)
            if s=='normal':paths[k]=x['nav']
            for ph,l,h in spans:
                tag=dict(key=k,cost=c,case=s,phase=ph);z=x['limits'][l:h];b=x['book'][l:h]
                met.append(dict(**tag,**funds.core.stats(x,j0,l,h),vsParent=funds.core.stats(x,parent,l,h)['relative'],blocked=sum(z[:,5]>1.e-7),attempts=sum(z[:,1]>1.e-9),restricted=z[:,5].sum(),gross=b[:,8].mean()/size,turn=b[:,10].sum()*365.25/(funds.core.days[h]-funds.core.days[l]),cash=b[:,0].sum(),fee=b[:,14].sum(),fund=b[:,15].sum()))
            for name,sh,drop,mm in guard.scenes:
                for clock,val,b,p in zip(['close','overlap'],pressure28(x,sh,drop,mm),pressure28(j0,sh,drop,mm),pressure28(parent,sh,drop,mm)):
                    risk.append(dict(cost=c,key=k,case=s,test=name,clock=clock,n100=sum(val>=1),peak=max(val),date=ds[1+int(val.argmax())],added=sum((val>=1)&(b<1)),vsParent=sum((val>=1)&(p<1)),removed=sum((val<1)&(p>=1))))
        for k in ['CW','JY30','JY31','JY31D','JY32','JY32D','JY33']:
            x=read28(c,k)if k!='JY33'else dict(np.load(D33/f'{c}-normal-JY33.npz'))
            j0=read28(c,'J01');s=guard.scenes[-1];a=pressure28(x,*s[1:])[0];b=pressure28(j0,*s[1:])[0]
            for i in np.flatnonzero((a>=1)&(b<1)):
                t=x['ages'][i];z=x['book'][i]-j0['book'][i]
                events.append(dict(cost=c,key=k,cut=ds[i],date=ds[i+1],ageC=t[0],ageV=t[1],cutC=t[2],cutV=t[3],changeC=z[6]/size,changeV=z[7]/size,baseline=b[i],actual=a[i]))
            for ph,l,h in spans:
                diff=money(x)[l:h]-money(j0)[l:h];leg=diff.sum(0);q,t=components(x);v,m=components(j0)
                cash.append(dict(cost=c,key=k,phase=ph,coreLog=sum(q[l:h]-v[l:h]),thirdLog=sum(t[l:h]-m[l:h]),crypto=leg[0],v7=leg[1],third=leg[2],cash=leg.sum()))
        names=list(paths);ret[c]=np.column_stack([np.diff(x)/x[:-1] for x in paths.values()])
        for i,k in enumerate(names):
            v=paths[k];b=paths['J01'];delta=np.diff(np.log(v/b));g={str(a):delta[a:h].sum()for a,h in old.blocks}
            pos=sorted([max(0,t)for t in g.values()],reverse=True);wins={}
            for n,t in product([126,252],[False,True]):
                f=rb.windows(ds,v,b,n,t);wins[str(n)+('T'if t else 'H')]=f['wins']/f['count']
            gates.append(dict(cost=c,key=k,**rb.dsr(ret[c],i,len(names)),**wins,**rb.concentration(g),ex1=np.expm1(delta.sum()-sum(pos[:1])),ex3=np.expm1(delta.sum()-sum(pos[:3]))))
    for n in [6,8]:
        r=rb.audit.pbo(ret,n,names);rbrows.append(dict(n=n,trials=len(names),pbo=r['pbo'],ties=sum(t['rank_fraction']==.5 for t in r['splits'])))
    for name,rows in [('metrics',met),('stress',risk),('added',events),('pbo',rbrows),('gates',gates),('attribution',cash)]:rowsave(A33,name+'.csv',rows)
    finish(A33,dict(orders=False,forward=0,qualified=[],family=names));print(verified(A33))
if __name__=='__main__':run()
