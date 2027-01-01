"""Fixed upstream shares. Compare the two training calibrations without selecting another strategy."""
from .z8_jms117_run import *
from . import z8_jms117_run as mainrun
G=root/'02a-isolation'
names0=['Q059','Q060','Q051','Q070']
def all_scale(c,w,alpha):
    # Only this diagnostic moves both sleeves; it is not part of strategy selection.
    with h.ledger(c,'joint', 'normal',alpha),last.fast():
        x,_=last.replay(c,w[cut:],'normal',1.075*alpha,False)
    engine,p=stage(c)
    weight=p.w.copy();weight[-cut-1:-1]=w[:cut]
    def fixedbank(cc,sem,th,wide):
        assert c==cc and sem=='live' and th=='price'and not wide
        return lambda *args:NS(**(vars(p)|dict(w=weight)))
    with patch.object(a.a.eng,'early_bank',fixedbank):
        y,t=engine(c,'109b',scale=1.075*alpha)
    v=y['nav'][-cut-1:];w0=y['cal'][-days[cut]-1:];r=y['rows'][-cut:]
    candidate=dict(nav=np.r_[v[:-1],v[-1]*x['nav'][cut:]/x['nav'][cut]]/v[0],cal=np.r_[w0[:-1],w0[-1]*x['cal'][days[cut]:]/x['nav'][cut]]/w0[0],
       turn=np.r_[r[:,10],x['turn'][cut:]],rows=np.r_[r[:,:8],x['rows'][cut:]])
    np.testing.assert_allclose(candidate['cal'][days],candidate['nav'],rtol=1.e-10)
    np.testing.assert_allclose(np.diff(candidate['nav'])/candidate['nav'][:-1],candidate['rows'][:,:3].sum(1),atol=1e-10)
    return candidate
def one(c,k):
    rec=read(P/f'{c}-{k}.json')
    d=rec['stats']
    x=load(pf(P,c,k));b=host(c)
    if float(d['scale'])==1.:single=x
    else:single=load(pf(P,c,k+'-fit'))
    ref=load(pf(P,c,k+'-fit')) if float(d['base'])!=1. else b
    target=min(a.vol(x),a.vol(b));high=k if a.vol(x)>=a.vol(b)else B
    gap=max(a.vol(x),a.vol(b))/target-1;best=(abs(a.vol(x)/a.vol(b)-1),1.,None)
    trace=[[1.,gap]]
    for n in range(5):
        if best[0]<=.005:break
        slope=1.+gap
        if n:
            (s0,g0),(s1,g1)=trace[-2:];slope=np.clip((g1-g0)/(s1-s0),.12,2.)
        alpha=round(float(np.clip(trace[-1][0]-gap/slope,.8/1.075,1.)),7)
        if any(abs(alpha-q[0])<1e-8 for q in trace):break
        y=all_scale(c,bank(c)[high],alpha)
        gap=a.vol(y)/target-1;trace.append([alpha,float(gap)])
        err=abs(gap if high==k else target/a.vol(y)-1)
        if err<best[0]:best=(err,alpha,y)
    err,alpha,z0=best
    if z0 is not None:z.store(pf(G,c,k),**z0)
    both=z0 if high==k and z0 is not None else x
    b0=z0 if high==B and z0 is not None else b
    results=[]
    for phase in ['design','full','late','actual','post']:
        l,r=clock[phase]
        raw=a.metric(x,b,l,r);u=a.metric(single,ref,l,r);v=a.metric(both,b0,l,r)
        delta=(single['rows'][l:r,:3]-both['rows'][l:r,:3]).sum(0)*S
        results.append(dict(key=k,cost=c,phase=phase,high=high,crypto=float(d['scale']),joint=alpha,error=err,steps=str(trace),singleError=d['err'],baseRaw=raw['cagr'],rawCM=raw['calmar'],
                         cryptoCAGR=u['cagr'],cryptoCM=u['calmar'],cryptoDD=u['dd'],cryptoRelative=u['relative'],cryptoAdv=u['excessCM'],
                         jointCAGR=v['cagr'],jointCM=v['calmar'],jointDD=v['dd'],jointRelative=v['relative'],jointAdv=v['excessCM'],
                         difference=(1+u['relative'])/(1+v['relative'])-1,cashC=delta[0],cashV=delta[1],cashT=delta[2],
                         v7Diff=(single['rows'][l:r,5]-both['rows'][l:r,5]).mean()))
    print(c,k,round(err,6),flush=True);return results
def run():
    if (G/'results.json').exists():return check(G)
    shas={}
    for c in costs:
        for k in names0:
            f=P/f'{c}-{k}.json';shas[f.name]=digest(f)
            for name,sha in read(f)['files'].items():assert digest(P/name)==sha
    writestage(G,'isolated',[I,h.P,M],dict(registry=shas,reference=names0,method='上轮已有四组申请固定资本份额、票、信号和价格，原始一档直接复用，仅重新标定全组合倍率，按更高波动侧和相同训练容差对照仅缩加密。全组合倍率下限沿用0.80。未启用新保护，两组都不用于排序。',engine=digest(Path(mainrun.__file__))),__file__)
    results=[]
    for c in costs:
        for k in names0:results+=one(c,k)
    csvout(G,'sameclock',results);done(G,original=names0)
if __name__=='__main__':
    try:run()
    except Exception:fail(G);raise
