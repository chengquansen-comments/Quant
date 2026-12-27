"""Ex-post, non-overlapping weekly attribution on the same SV23 opportunity set."""
from durability import *
from lens24 import combo,primary,m,pf
def tables():
    tab=defaultdict(list)
    cfg=m.read(combo/'protocol.json')
    b,j=cfg['controls']
    names=cfg['parameters']['sequence'];sv23=next(k for k in names if '23-shared' in k)
    aux,paths=m.reader(combo);ds=aux['dates'].tolist();ids={t:i for i,t in enumerate(ds)}
    samples=read(H/'demands.csv')
    for c in ('main','stress'):
        fixed=defaultdict(list)
        for item in samples:
            if item['source']=='first_attempt'and item['complete']=='1'and item['cost']==c:
                fixed[item['week']].append(item)
        tags=np.zeros(len(ds)-1,int)
        cuts=[]
        for week,arr in sorted(fixed.items()):
            a=min(ids[obs['signal']]for obs in arr);v=max(ids[obs['end_day']]for obs in arr)
            assert a<v and np.all(tags[a:v]==0)
            n=sum(int(q['authorized'])for q in arr)
            tag=1 if n==0 else 2 if n<len(arr)else 3
            tags[a:v]=tag
            cuts.append((a,v,tag,week,len(arr),n))
        category=['outside','none','mixed','all']
        for k in names:
            if '24-' not in k:continue
            for ref in [b,sv23]:
                y=paths[c,k,'normal'];x=paths[c,ref,'normal']
                delta=pf.contributions(y)-pf.contributions(x)
                z=delta.sum(1)
                gross=y['gross'][:,1]-x['gross'][:,1]
                report=dict(cost=c,key=k,baseline=ref)
                assert abs(np.expm1(z.sum())-(y['nav'][-1]/x['nav'][-1]-1))<1e-9
                for a,v,t,w,n,yes in cuts:
                    tab['weekly_pairs'].append(dict(**report,week=w,signal=ds[a],through=ds[v],status=category[t],
                        legs=n,authorized=yes,n=v-a,net_log=z[a:v].sum(),semi_log=delta[a:v,1].sum(),mean_v7_gross_delta=np.mean(gross[a:v])))
                for t,n in enumerate(category):
                    take=tags==t
                    tab['weekly_decomposition'].append(dict(**report,status=n,count=sum(q[2]==t for q in cuts),sessions=sum(take),
                       net_log=z[take].sum(),semi_log=delta[take,1].sum(),mean_v7_gross_delta=ap(gross[take])))
                for name,mask in [('all',np.ones(len(z),bool)),('pre',np.array(ds[:-1])<'2025-09-05'),('post',np.array(ds[:-1])>='2025-09-05')]:
                    gy=y['gross'][mask].mean(0);gx=x['gross'][mask].mean(0)
                    target=np.minimum(gy,gx)
                    def balance(q,u):
                        g=q['legs'][mask]@np.divide(target,u,out=np.ones_like(u),where=u>0)
                        return np.log1p(g).sum()
                    tab['efficiency'].append(dict(**report,period=name,n=sum(mask),relative=np.expm1(z[mask].sum()),
                        matched=np.expm1(balance(y,gy)-balance(x,gx)),v7_gross=gy[1],base_v7_gross=gx[1],
                        lower=sum(gross[mask]<-1e-10),higher=sum(gross[mask]>1e-10),mean_v7_delta=gy[1]-gx[1],
                        net_log=z[mask].sum(),crypto_log=delta[mask,0].sum(),semi_log=delta[mask,1].sum(),third_log=delta[mask,2].sum()))
    return tab
if __name__=='__main__':emit(tables(),True)
