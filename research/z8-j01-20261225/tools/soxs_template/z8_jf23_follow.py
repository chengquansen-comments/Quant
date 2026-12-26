"""JF23-R3. Correlated uncertainty and available positions for the follow-up diagnostic."""
from .z8_jf23_refresh_r2 import *
result=root.with_name('z8-jf23-follow_20261226')
def run():
    result.mkdir(exist_ok=True)
    p=read_json(speed/'protocol.json')
    p.update(strategy_id='Z8.JF23-follow',variants={'Z8.JF23-R3@0.1.0':'新增变化主导样本复核'},
        data_visibility=dict(parent=verified(speed),basis=verified(events),code=digest(Path(__file__))),
        scoring='事后复核JF23-R2新增贡献大于移出贡献的原21/5/5样本。复算63及126个共同期循环块、逐年、剔除最有利三个日期、同日市场差和两条基线正目标贡献。按同日均值，现金按同日入选腿相加。没有选优或晋升权。')
    freeze(result,p)
    z=arrays();ds=z['dates'].tolist();ref=reference(ds)
    q=jd.data(speed,'events');raw=[]
    lookup={(r['asset'],r['day']):r for r in jd.data(extra,'signals')}
    for r in q:
        rec=lookup[r['asset'],r['day']]
        assert rec['fresh_leads']=='1'
        raw.append((assets.index(r['asset']),ds.index(r['day']),int(rec['state']),float(r['realized']),float(rec['excess'])))
    rng=np.random.default_rng(212223);out=[];cash=[];res=[]
    for ph,l,h in spans:
        for test,(a,b)in pairs.items():
            x,y=[bydate(raw,t,l,h,range(4))for t in (a,b)]
            value=np.zeros((h-l,4))
            for j,k in enumerate([x,y]):
                for i,v in k.items():value[i-l,j]=v[0];value[i-l,2+j]=1.
            baseline=gap(x,y)
            ranked=[]
            for t in set(x)|set(y):
                a0,b0=[{i:q for i,q in k.items()if i!=t}for k in [x,y]]
                ranked.append((baseline-gap(a0,b0),t))
            favorable=set(i for _,i in sorted(ranked,reverse=True)[:3])
            short=gap(*[{i:q for i,q in k.items()if i not in favorable}for k in [x,y]])
            for yr in sorted(set(d[:4]for d in ds[l:h])):
                res.append(dict(phase=ph,test=test,omitted=yr,gap=gap(*[{i:q for i,q in k.items()if ds[i][:4]!=yr and ds[i+5][:4]!=yr}for k in [x,y]])))
            for length in [63,126]:
                N=h-l;cs=np.vstack((np.zeros(4),np.cumsum(np.concatenate([value,value[:length]]),axis=0)))
                i=rng.integers(0,N,(5000,int(np.ceil(N/length))))
                e=i+length;e[:,-1]-=length*i.shape[1]-N
                s=(cs[e]-cs[i]).sum(1);s=s[(s[:,2]>0)&(s[:,3]>0)]
                g=s[:,0]/s[:,2]-s[:,1]/s[:,3]
                out.append(dict(test=test,phase=ph,block=length,countA=len(x),countB=len(y),gap=baseline,valid=len(g),lower=np.quantile(g,.025),upper=np.quantile(g,.975),
                    after3=short,removed=','.join(ds[d]for d in sorted(favorable)),relative=np.mean([r[1]for r in x.values()])-np.mean([r[1]for r in y.values()])))
            for (c,key),(pnl,w) in ref.items():
                for state in [a,b]:
                    v=defaultdict(float);ret=defaultdict(list)
                    for j,t,k,r,_ in raw:
                        if k==state and l<=t<h and w[t,j]>1.e-10:
                            v[t]+=pnl[t:t+5,j].sum()
                            ret[t].append(r)
                    arr=np.array(list(v.values()))
                    cash.append(dict(test=test,phase=ph,kind=states[state],cost=c,key=key,days=len(v),mean=arr.mean()if len(arr)else None,
                        median=np.median(arr)if len(arr)else None,price=np.mean([np.mean(s)for s in ret.values()])if len(arr)else None))
    for n,q in [('robust',out),('existing',cash),('years',res)]:rowsave(result,n+'.csv',q)
    finish(result,dict(events=len(raw),forward=0));print(verified(result))
if __name__=='__main__':run()
