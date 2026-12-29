"""Post-screen falsification only. Never in the original selection set."""
from .z8_mx_challenge import *
from . import z8_mx_engine as orig
from .z8_jy_recombine_audit_r1 import pressure28
L=HOME/'06-origin'
parts={'21':('14','before'),'22':('14','after'),'23':('price','before'),'24':('price','after'),
       '25':('price','none'),'26':('104','both'),'27':('106','both'),'28':('price','reset'),
       '29':('price','126'),'30':('price','154'),'31':('daily','before'),'32':('daily','after')}
more={k:'Z8.MX'+k+'@0.1.0' for k in parts}
def changed(c,n):
    def picker(x,t):return rt.rank_history(x,1,int(n),True)
    opts=m.d.locally(orig.early_bank,score=picker)(c,'live','price',False)
    z=m.d.locally(book.simulate,bank=opts)('R',c)
    px,off=rt.panel()
    names=[]
    for i,d in enumerate(rt.ds):
        if not i or d[:7]!=rt.ds[i-1][:7]:q=rt.best(picker(px[:off+i+1],n))
        names.append(q)
    def who(k,s,unused):return m.d.locally(rt.route_policy,calendar=lambda *args:np.array(names))('price',s,[])
    return m.d.locally(orig.engine,policy=who),z
def extra(c):
    boot()
    pairs={}
    for k,(t,mode)in parts.items():
        code=L/f'{c}-{k}.npz'
        if code.exists():continue
        v='cool'if t=='daily'else 'live'
        if t not in pairs:
            if t in ('104','106'):f,pre=changed(c,t)
            else:f,pre=engine,early(c,{'14':'07','price':'10','daily':'01'}[t])
            ref=anchored(c,'R')if t=='daily'else f(c,'normal',None,inp(c)['base'],leg(c,v),[t]*1301,['base']*1301,None)
            pairs[t]=f,pre,ref
        f,pre,ref=pairs[t]
        kind=mode if mode in ('reset','126','154')else 'clip'
        a='base' if mode in ('none','after')else 'clip'
        b='base' if mode in ('none','before')else kind
        keys=[a]*982+[b]*319
        request=np.r_[inp(c)['base'][:982],inp(c)[b][982:]]
        late=f(c,'normal',None,request,leg(c,v),[t]*1301,keys,ref)
        if mode=='none':np.testing.assert_array_equal(late['nav'],ref['nav'])
        x=join(late,pre)
        if mode in ('before','after'):
            q={'14':('07','06'),'price':('10','25'),'daily':('01','R')}[t][mode=='after']
            other=joint(c,q)if q in spec else join(ref,pre)
            np.testing.assert_allclose(x['nav'][:LAUNCH+1],other['nav'][:LAUNCH+1],rtol=1.e-10)
        store(code,**x)
        print(c,k,flush=True)
def start_origin():
    checkcodes(P)
    seal(L,'mechanism',dict(variants=more,posthoc=parts,
         cause='事后反证，原对照保持原口径。仅留双币上行波动偏移或仅换入篮后三币核，重演订单、资金和仓龄。10的第三仓首尾105取相邻104、106；三币核126和154；五月转熊恢复。不会重新排名。'),[P,U])
    with ProcessPoolExecutor(2)as pool:list(pool.map(extra,COST))
    sealend(L,n=len(parts)*2,labels=more)
if __name__=='__main__':
    try:start_origin()
    except Exception as e:fail(L,e);raise
