"""MX dual-cost independent sleeve substitution under the R approval and settlement ledger."""
from .z8_mx_design import *
def load(f):
    with np.load(f)as z:return dict(z)
@lru_cache(None)
def inp(c):return load(U/f'{c}.npz')
@lru_cache(None)
def leg(c,v):
    if v=='cool':return rt.motor.industry8(c,v)
    return m.d.locally(m.industry.__wrapped__,V=SV/'inside2')(c,'SV44-'+v)
def score(x,k):
    if k in ('after','before'):
        ix=np.arange(-126,1,14);ix[1:-1]+=1 if k=='after'else -1
        return rt.rank_history(x[len(x)-1+ix],1,9)
    if k=='price':return rt.rank_history(x,1,105,True)
    return rt.rank_history(x,1 if k=='daily'else int(k))
@lru_cache(None)
def monthly(k,ex=False):
    px,off=rt.panel();h=-1;v=[]
    for i,d in enumerate(rt.ds):
        if not i or d[:7]!=rt.ds[i-1][:7]:
            h=rt.best(score(px[:off+i+1],k),3 if ex else -1)
        v.append(h)
    result=np.array(v)
    if k in ('daily','14','21','42','price'):
        name={'daily':'RT01','14':'RT03-14','21':'RT03','42':'RT03-42','price':'RT02-105'}[k]
        np.testing.assert_array_equal(result,rt.calendar(name,ex))
    return result
def policy(k,scenario,bands):
    def schedule(label,ex=False):
        last=-1;arr=[]
        for i,day in enumerate(rt.ds):
            if i==0 or rt.ds[i-1][:7]!=day[:7]:
                last=monthly(label[i],ex)[i]
            arr.append(last)
        return np.array(arr)
    return m.d.locally(rt.route_policy,calendar=schedule)(k,scenario,[])
@lru_cache(24)
def anchored(c,k,s='normal'):
    r=anchor[k]
    row=next(v for v in read_json(r.BUNDLE/f'{c}-proof.json')['paths'] if v['case']==s)
    f=ROOT/row['archive'];r.match(f,row['sha256'])
    return load(f)
@lru_cache(None)
def boot():
    m.boot()
@lru_cache(None)
def native():
    m.nt.prepare_native()
def strategy(p):
    if isinstance(p,str):return [spec[p]]*1301
    assert len(p)==1300
    return [spec[k]for k in [*p,p[-1]]]
def post(c,plan,s='normal',scale=None,shadow=None):
    if isinstance(plan,str) and plan in anchor and scale is None:
        return anchored(c,plan,s)
    boot()
    if s=='native':native()
    if plan=='B':return m.settled(c,m.netset['JLR96'],s,scale)
    seq=strategy(plan)
    crypto,sv,th=[list(v) for v in zip(*seq)]
    x=inp(c)
    requests=np.stack([x[k if k!='own' else 'clip'][i]for i,k in enumerate(crypto)])
    if len(set(sv))==1:
        legpair=leg(c,sv[0])
    else:
        legpair=tuple(np.stack([leg(c,sv[i])[j0][i]for i in range(1301-j0)])for j0 in (0,1))
    prefix=any(k not in ('base','wide','own')for k in crypto[:982]) and s!='native'
    if prefix and shadow is None:
        # Counterfactual R crypto, with the same semi decisions, third roster, execution, and approvals.
        if set(sv)=={'cool'}and set(th)=={'daily'} and scale is None:shadow=anchored(c,'R',s)
        else:
            routes={('cool','daily'):'R',('live','daily'):'02',('cool','14'):'03',('live','14'):'06'}
            names=[routes.get((v,t)) for v,t in zip(sv[:-1],th[:-1])]
            if all(names):
                shadow=post(c,names,s,scale)
            else:
                shadow=engine(c,s,scale,x['base'],legpair,th,['base']*1301,None)
    return engine(c,s,scale,requests,legpair,th,crypto,shadow)
def engine(c,s,scale,requests,legpair,th,crypto,shadow):
    mk=lambda cost,scene:policy(th,scene,())
    adapter=NS(play7=m.d.locally(rt.isolated,make_policy=mk))
    up=inp(c)['up']
    class Prefix(rt.motor.Gate):
        def __init__(self,*args):
            super().__init__(*args)
            self.lastTilt=np.zeros(2)
        def apply(self,i,raw,share,r,common,fv):
            if not self.native and i<982 and crypto[i] not in ('base','wide'):
                f=common[:4]*share if crypto[i]=='own' else shadow['goal'][i,:4].copy()
                t=max(0,i-int(s=='single'))
                pair,self.lastTilt=tilt.pre_entry(f[1:3],up[t],self.lastTilt)
                assert abs(sum(pair)-sum(f[1:3]))<1.e-9 and abs(f[3])<1.e-10
                f[1:3]=pair
                if max(abs(common[:4]*share-f))>1.e-14:common[:4]=f/share
            else:self.lastTilt[:]=0.
            return super().apply(i,raw,share,r,common,fv)
    run=m.d.locally(rt.motor.allocate,base7=adapter,Gate=Prefix)
    z=run(c,('same','cool','ends'),s,scale,coin_override=requests,leg_override=legpair)
    pnl=z['raw']if s=='native'else m.money(z)
    np.testing.assert_allclose(np.diff(z['nav'])/z['nav'][:-1],pnl.sum(1)/S,atol=1.e-9)
    if s!='native':
        assert not z['goal'][:982,3].any()
        assert max(z['prior']-z['book'][:,4]/S)<1.e-9
        np.testing.assert_allclose(z['nav'],z['cal'][days[CUT:]-days[CUT]],rtol=1.e-10)
    return z
def early_bank(c,v,t,wide):
    # R10 early market and prior positions are retained. The same directional history is recomputed back to warm-up.
    def update(p,a):
        if v!='cool':
            hist=load(SV/'check'/f'{c}-SV44-{v}_early.npz')
            np.testing.assert_array_equal(a['dates'],hist['dates'])
            a.update(x=hist['x'],exp=hist['e'],flow=np.vstack((a['flow'][0],hist['flow'])),turn=hist['turn'])
        if t!='daily':
            for i in range(j.start,len(p.ds)):
                if p.ds[i][:7]!=p.ds[i-1][:7]:
                    p.score[i]=score(p.cl[:i+1],t)
    code=inspect.getsource(book.bank)
    for old,new in [("    n=len(p.ds);","    update(p,a)\n    n=len(p.ds);"),("    pre=p.ds<","    plug(data)\n    pre=p.ds<")]:
        assert code.count(old)==1
        code=code.replace(old,new)
    def plug(data):
        if wide:data[1022:-1]=inp(c)['early'][1022:]
    env=dict(vars(book),update=update,plug=plug)
    exec(compile(code,'<R10 early held-through proxy>','exec'),env)
    return env['bank']
def earlyname(c,key):
    cr,v,t=spec[key]
    return f'early-{c}-{v}-{t}-{int(cr=="wide")}.npz'
def early(c,key):
    cr,v,t=spec[key]
    if key=='B':return load(ten.RUN/f'B-{c}.npz')
    if v=='cool'and t=='daily'and cr!='wide':return load(ten.RUN/f'R-{c}.npz')
    f=P/earlyname(c,key)
    if not f.exists():
        fn=m.d.locally(book.simulate,bank=early_bank(c,v,t,cr=='wide'))
        z=fn('R',c)
        assert z['dates'][j.start]==dates[0]
        store(f,**z)
    return load(f)

def join(z,y):
    i=j.start
    earlyrows=y['rows'][i:]
    assert len(earlyrows)==CUT
    earlycal=y['cal'][(np.datetime64(dates[0])-np.datetime64(y['dates'][0])).astype(int):]
    nav=np.r_[y['nav'][i:-1],y['nav'][-1]*z['nav']/S]/y['nav'][i]
    cal=np.r_[earlycal[:-1],earlycal[-1]*z['cal']/S]/y['nav'][i]
    b=z['book']
    rows=np.r_[earlyrows[:,:8],np.c_[m.money(z),b[:,[8,6,7,5,4]]]/S]
    np.testing.assert_allclose(nav,cal[days],rtol=1.e-10)
    np.testing.assert_allclose(nav[1:]/nav[:-1]-1,rows[:,:3].sum(1),atol=1.e-10)
    np.testing.assert_allclose(rows[:,3],rows[:,4:7].sum(1),atol=1.e-10)
    return dict(nav=nav,cal=cal,rows=rows,turn=np.r_[earlyrows[:,10],b[:,10]],bridge=y['bridge'])
