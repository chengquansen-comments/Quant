"""Label-only opportunity and strictly causal applications, kept separate."""
from .z8_jms108_design import *
@lru_cache(2)
def host(c):return a.pathM(c,B)
def oracle(r,y,n,offset):
    w=np.zeros(len(y))
    for i in range(offset,len(y),n):
        s=slice(i,i+n)
        g=1+r[s];v=y[s]
        if not v.any()or sum(v/g)<=0:continue
        assert min(g+v)>0
        if sum(v/(g+v))>=0:w[s]=1.;continue
        l,h=0.,1.
        for _ in range(40):
            u=(l+h)/2.
            if sum(v/(g+u))>0:l=u
            else:h=u
        w[s]=(l+h)/2
    return w
def run():
    if (I/'results.json').exists():return check(I)
    check(D);freeze(I,'space',[D,Q,K,JI,M],dict(method='仅估算，母版净收益加四腿目标差×同窗扣资金费的标记收益。宽松情形可选择零至全部差额，按5期首端、四个偏移及单期分组事后最大化对数财富。另按差异目标变动补收费及因果申请。原组合所有费用保留。未重算调拨、成交，周末沿用原曲线形状。事后不参与排名。'),__file__)
    feat=features()
    src0=rows();proof=[];summary=[];daily=[];records=[]
    for pm in permutations(range(3)):
        if pm==(0,1,2):continue
        v=m.signals(*src0[:2],[src0[2][i]for i in pm],[src0[3][i]for i in pm],dates[-1])
        assert v==feat;proof.append(dict(test=str(pm),error=0))
    for end in ('2024-12-31','2025-09-04','2026-05-15'):
        for0=m.signals(*src0,end);assert for0=={d:q for d,q in feat.items()if d<=end}
        proof.append(dict(test=end,error=0))
    for n in (0,1,2,4):
        panel=(src0[2]+[src0[2][0]])[:n];opening=(src0[3]+['9999-01-01'])[:n]
        v=m.signals(*src0[:2],panel,opening,dates[-1])
        if n==4:assert v==feat
        if n==2:assert all(v[d]==feat[d]for d in feat if d<'2025-09-05')
        assert all(np.isfinite(x['target']).all()for x in v.values())
        proof.append(dict(test='members'+str(n),error=0))
    for c in costs:
        raw,cap,ds=data(c);b=host(c)
        tick=load(Q/f'main-{c}.npz');gain=tick['gain'][-1300:]
        np.testing.assert_array_equal(tick['cut'][-1300:],ds[:-1])
        assert not gain[:982,3].any()
        gate=m.schedule(ds,feat,raw)
        assert not raw[:982,3].any()
        for j,d in enumerate(ds[:-1]):
            v=feat[d];daily.append(dict(cost=c,day=dates[cut+j],cut=d,bull=v['bull'],mode=v['mode'],shock=v['shock'],blocked=v['blocked'],members=v['active'],original=sum(raw[j]),btc=raw[j,0],one=cap[j],**{f'loop{t+1}':g for t,g in enumerate(gate[j])}))
        sets={B:raw,C:load(JI/f'{c}.npz')[J]}
        np.testing.assert_array_equal(sets[C][:982],raw[:982])
        for k,(kind,i,amount) in allopt.items():
            q=m.allocate(raw,gate[:,i-1],cap,kind,amount)
            assert not q[:982,3].any()
            assert np.all(q[:,0]+1e-10>=raw[:,0])
            ix=[0,3,1,2]
            np.testing.assert_allclose(q[:,ix],m.allocate(raw[:,ix],gate[:,i-1],cap,kind,amount),atol=1e-12)
            sets[k]=q
        z.store(I/(c+'.npz'),**sets)
        ret=np.diff(b['nav'])/b['nav'][:-1]
        def preview(name,kind,diff,w,n,off):
            u=diff*w[:,None];adv=(gain*u).sum(1)
            turn=abs(np.diff(u,axis=0,prepend=np.zeros((1,4)))).sum(1);turn[-1]+=abs(u[-1]).sum()
            extra=.001 if c=='main'else .003
            for fee in [False,True]:
                path=ret.copy();path[cut:]+=adv-(turn*extra if fee else 0.)
                assert (path>-1.).all()
                nav=np.r_[1.,(1+path).cumprod()];cal=b['cal']*(nav/(b['nav']/b['nav'][0]))[np.searchsorted(days,np.arange(len(b['cal'])),side='right')-1]
                def draw(x):return max(1-x/np.maximum.accumulate(x))
                growth=nav[-1]**(365.25/days[-1])-1.
                summary.append(dict(cost=c,key=name,kind=kind,n=n,offset=off,fee=fee,active=sum(abs(u).sum(1)>1.e-10),extra=turn.sum(),cagr=growth,dd=draw(cal),cm=growth/draw(nav),relative=nav[-1]*b['nav'][0]/b['nav'][-1]-1))
        for kind in 'FI':
            mask=np.array([not feat[d]['blocked'] and (feat[d]['mode']=='bear'or sum(raw[i])>1.e-10) for i,d in enumerate(ds)],float)
            delta=(m.allocate(raw,mask,cap,kind)-raw)[:-1]
            adv=(delta*gain).sum(1)
            for n,off in [(5,t)for t in range(5)]+[(1,0)]:
                w=oracle(ret[cut:],adv,n,off)
                preview('oracle',kind,delta,w,n,off)
            for group,(l,h) in (segments|{'dual':(cut,1091)}).items():
                sl=slice(max(l-cut,0),h-cut)
                ix=np.flatnonzero(delta[sl,0]>1.e-10)
                a0=adv[sl][ix];valid=a0!=0
                records.append(dict(cost=c,mode=kind,phase=group,days=len(a0),wins=int(sum(a0>0)),pos=a0[a0>0].sum(),neg=a0[a0<0].sum(),net=a0.sum()))
        for k in config:
            preview(k,k[0],(sets[k]-raw)[:-1],np.ones(1300),0,0)
    for tab,rec in [('summary',summary),('support',records),('daily',daily),('checks',proof)]:csvout(I,tab,rec)
    done(I,targets=len(allopt),trials=len(config),label_only=True)
if __name__=='__main__':
    try:run()
    except Exception:fail(I);raise
