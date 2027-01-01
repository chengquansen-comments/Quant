"""Full two-price engine. Exact equal-risk normalization on the train prefix only."""
from .z8_jms117_engine import *
from . import z8_jms117_engine as engine0
rank=h.original.rank
def part(x):
    return dict(h.part(x),v7_error=x['v7_error'])
def archive(c,k):
    q=h.retrieve(c,k)[0]
    x=attach(c,q,bank(c)[k],False,False)
    error=np.max(abs(pre_v(x)-pre_v(host(c))))
    assert error<1e-10
    return dict(x,v7_error=np.array(error))
def estimate(x,goal):
    v=x['rows'][:train,:3]
    r=v[:,0];p=v[:,1:].sum(1)
    grid=np.linspace(.25,1.,151)
    cov=np.cov(np.stack([r,p]),ddof=1)
    var=grid**2*cov[0,0]+2*grid*cov[1,0]+cov[1,1]
    return float(grid[np.argmin(abs(var-goal**2/252.))])
def solve(w,c,k,p):
    comp=k in diag
    paths=[]
    def test(factor,apply,side):
        if side==B:
            f=p/('ctrl-'+c+'-'+str(round(factor*1e7))+'.npz')
            if f.exists():return load(f)
        y,_=replay(c,apply,factor,guard=side!=B and not comp)
        paths.extend(dict(e,side=side)for e in h.CARRY)
        if side==B:z.store(f,**part(y))
        return y
    x=archive(c,k) if comp else test(1.,w,k)
    b=host(c)
    high=k if a.vol(x)>=a.vol(b) else B
    ref=x if high==k else b
    expected=fit=min(a.vol(b),a.vol(x))
    gap=a.vol(ref)/fit-1.;trace=[[1.,float(gap)]]
    err0=abs(a.vol(x)/a.vol(b)-1.)
    best=(err0,1.,None)
    for attempt in range(5):
        if best[0]<=.005:break
        if attempt==0:
            alpha=estimate(ref,expected)
            if high==B:alpha=round(alpha,2)
            alpha=min(.99,alpha)
        else:
            (s0,g0),(s1,g1)=trace[-2:]
            slope=float(np.clip((g1-g0)/(s1-s0),.12,2.))
            alpha=np.clip(s1-g1/slope,.25,1.)
            if min(abs(alpha-r[0]) for r in trace)<.00005:
                near=sorted([(s,g)for s,g in trace if g<0],reverse=True)
                if near and min(s for s,g in trace if g>=0)>near[0][0]:
                    alpha=.5*(min(s for s,g in trace if g>=0)+near[0][0])
                else:break
        alpha=round(float(alpha),7)
        if any(alpha==r[0]for r in trace):break
        y=test(alpha,w if high==k else bank(c)[B],high)
        gap=a.vol(y)/fit-1.;trace.append([alpha,float(gap)])
        err=abs((a.vol(y)/fit if high==k else fit/a.vol(y))-1.)
        if err<best[0]:best=(err,alpha,y)
    err,alpha,test0=best
    adjusted=test0 if high==k and test0 is not None else x
    control=test0 if high==B and test0 is not None else b
    assert abs(abs(a.vol(adjusted)/a.vol(control)-1.)-err)<1e-10
    raw=last.auditrow(x,b);eq=last.auditrow(adjusted,control)
    fields=dict(key=k,cost=c,high=high,scale=alpha if high==k else 1.,base=alpha if high==B else 1.,matched=int(err<=.005),err=err,steps=str(trace),
        v7=float(x['v7_error']),v7risk=float(test0['v7_error'])if test0 is not None else float(x['v7_error']),
        **eq,**{'raw'+j:v for j,v in raw.items()})
    return fields,paths,x,test0
def measure(job):
    p,c,k=job
    out=p/f'{c}-{k}.json'
    if out.exists():
        rec=read(out)
        for f,g in rec['files'].items():assert digest(p/f)==g
        return rec['stats']
    t0=time.time()
    try:
        w=bank(c,p if p==E else I)[k]
        stats,events,x,y=solve(w,c,k,p)
        files={}
        for n,z0 in [(k,x),(k+'-fit',y)]:
            if z0 is not None:
                f=pf(p,c,n);z.store(f,**part(z0));files[f.name]=digest(f)
        save(p,out.name,dict(stats=stats,elapsed=time.time()-t0,files=files,handover=events))
        return stats
    except Exception:
        save(p,'error-'+out.name,dict(error=traceback.format_exc()[-3200:]))
        raise
def family(p,keys,aliases,add=()):
    jobs=[(p,c,k)for k in [*keys,*add] if aliases.get(k,k)==k for c in costs]
    result={};ordered=[];steps=[];roll=[]
    poolsize=int(os.getenv('JMS117_WORKERS','7'))
    with ProcessPoolExecutor(poolsize)as pool:
        jobs.sort(key=lambda j: list(keys).index(j[2]) if j[2]in keys else -1)
        todo={(k,c):pool.submit(measure,(p,c,k)) for p,c,k in jobs}
        for k in [*add,*keys]:
            key=aliases.get(k,k)
            for c in costs:
                row=todo[key,c].result()if (key,c)in todo else read(P/f'{c}-{key}.json')['stats']
                result[c,k]=dict(row,alias=key)
                rec=read((p if (key,c)in todo else P)/f'{c}-{key}.json')
                for u in rec['handover']:roll.append(dict(u,key=k))
            if k in keys:
                ordered.append(k)
                winner=max(ordered,key=lambda q:rank(result,q))
                steps.append(dict(loop=len(ordered),label=k,alias=key,leader=winner,eqLow=rank(result,k)[1],leaderLow=rank(result,winner)[1],both=rank(result,k)[2],raw=rank(result,k)[3]))
                csvout(p,'loops',steps)
                if len(ordered)%5==0 or p==E:print(p.name,len(ordered),winner,round(rank(result,winner)[1],4),time.strftime('%H:%M:%S'),flush=True)
            csvout(p,'fit',list(result.values()))
    if roll:csvout(p,'carry',roll)
    return result
def run():
    if (P/'results.json').exists():return check(P)
    check(D);check(I)
    writestage(P,'trials',[D,I,h.P,h.E],dict(method='申请乘数仅作用于四币两条授权输入，基础杠杆严格1.075。首轮按训练期分仓协方差估计候选或正式侧降档，首个正式侧用0.01刻度，随后按实际重放误差割线更新，容差0.5%，最多5步。正式对照无新增保护。另读旧版7条加密申请，只更新前109期以冻结V7输入，后1300期原倍率直接复用；只在配平时重演相应高侧。每条记录原与配平的基础误差、持仓及交接。无未授权实盘。',script=digest(Path(engine0.__file__))),__file__)
    same=read(I/'aliases.json')
    data=family(P,list(fixed),same,list(diag))
    winner=max(fixed,key=lambda k:rank(data,k))
    done(P,loops=100,diagnostic=7,winner=winner,rank=rank(data,winner))
if __name__=='__main__':
    try:run()
    except Exception:fail(P);raise
