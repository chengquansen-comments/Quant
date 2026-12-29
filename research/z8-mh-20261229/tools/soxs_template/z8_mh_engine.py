"""Three sleeves in the inherited account. The extra brake acts before margin approval."""
from .z8_mh_design import *
@lru_cache(2)
def prepared(c):return eng.load(I/f'{c}.npz')
def splitkey(k):return arms[k] if k in arms else (k,'old','none')
def form(v):
    if not np.any(v):return eng.engine
    # No reuse of the nominal amount withheld from the V7 sleeve.
    src=inspect.getsource(eng.engine)
    oldline="            return super().apply(i,raw,share,r,common,fv)"
    insert="""            day=i+(1206 if self.native else 0)-int(s=='single')
            allowed=1-float(brakes[max(0,day)])
            if fv>allowed and fv>0:
                common[4:]*=allowed/fv
                fv=allowed
"""
    assert src.count(oldline)==1
    ns=dict(vars(eng),brakes=v)
    exec(compile(src.replace(oldline,insert+oldline),'<MH lower approval>','exec'),ns)
    return ns['engine']
@lru_cache(12)
def reference(c,p,v,case,scale):
    if scale is None and p=='07'and v=='none':
        if case=='normal':return eng.load(z.latefile(c,'06'))
        if (z.W/f'{case}-{c}.npz').exists():return eng.load(z.W/f'{case}-{c}.npz')
    th=[z.spec[p][2]]*1301
    return form(prepared(c)['v_'+v])(c,case,scale,eng.inp(c)['base'],eng.leg(c,'live'),th,['base']*1301,None)
def replay(c,k,case='normal',scale=None,spans0=(),sub=None,wide=False,dynamic=None):
    p,q,v=splitkey(k);parent=z.spec[p][2]
    eng.boot()
    if case=='native':eng.native()
    data=prepared(c);req=data[q].copy()if sub is None else sub.copy()
    slow=data['v_'+v].copy()
    if dynamic is not None:
        for i,other in enumerate(dynamic):
            assert arms[other][0]==p
            req[i]=data[arms[other][1]][i]
            slow[i]=data['v_'+arms[other][2]][i]
        req[-1]=data[arms[dynamic[-1]][1]][-1]
    for l,h in spans0:
        first=max(0,l-CUT);last=h-CUT
        assert first<last<=1300
        req[first:last]=data['old'][first:last]
        slow[first:last]=0.
    fn=form(slow);th=[parent]*1301
    leg=eng.leg(c,'live')
    shadow=None
    if case!='native'and not wide:
        if spans0 or dynamic is not None:
            shadow=fn(c,case,scale,eng.inp(c)['base'],leg,th,['base']*1301,None)
        else:shadow=reference(c,p,v,case,scale)
    return fn(c,case,scale,req,leg,th,['wide' if wide else 'clip']*1301,shadow)
@lru_cache(8)
def start_book(c,p):return z.early(c,p)
def joined(c,k,x):
    p=splitkey(k)[0]
    return eng.join(x,start_book(c,p))
def latefile(c,k):return P/f'{c}-{k}.npz'
@lru_cache(120)
def trial(c,k):
    if k in controls:return z.joint(c,k)
    return eng.load(P/f'joint-{c}-{k}.npz')
def late(c,k):
    return eng.load(z.latefile(c,k) if k in controls else latefile(c,k))
def work(c):
    t=time.time()
    for p in parents:
        original=replay(c,p)
        z0=late(c,p)
        for f in ('nav','cal','book','goal','core','order','decision','ages','limits'):
            np.testing.assert_allclose(original[f],z0[f],rtol=1.e-10,atol=1.e-9)
        for k,(host,q,v) in arms.items():
            if host!=p:continue
            x=replay(c,k)
            y=joined(c,k,x)
            if v=='none':
                for f in ['nav','goal','book','core','order']:
                    n=982+int(f=='nav')
                    np.testing.assert_array_equal(x[f][:n],z0[f][:n])
            np.testing.assert_allclose(y['nav'][:1],[1.])
            store(latefile(c,k),**x)
            store(P/f'joint-{c}-{k}.npz',**y)
            print(c,k,round(time.time()-t,1),flush=True)
def run():
    check(I)
    lock(P,'replay',protocol|dict(parity='七号与十号独立复算，币种单改入篮前必须逐期一致。V7与仓龄取严，风险释放不重复使用。'),[I,z.P,z.W],ids)
    with ProcessPoolExecutor(2)as pool:list(pool.map(work,COST))
    seal(P,n=len(COST)*len(arms),parentChecks=4)
if __name__=='__main__':
    try:run()
    except Exception as e:fail(P,e);raise
