"""Z8.J01-J03: one settlement book, independent choices of the overlay and coin clock."""
from . import z8_durable_run as du,z8_style355_run as st,z8_cycle351_run as cyc,z8_durable_native as nt
from .z8_style355_run import (np,SimpleNamespace,Path,read_json,digest,verify,freeze,finish,
    data,store,rowsave,gate,cost,locally,groups,quotes,jt,product,ProcessPoolExecutor)
from tools.data_center.storage import atomic_write,canonical
from datetime import date
from functools import lru_cache
from collections import Counter
import json,inspect
root=du.root.with_name('z8-jmix195_20261225')
base=du.v18
vote=du.main[0]
mean=cyc.mix
style=next(k for k,v in st.params.items() if v['n']==355 and v['center']==25)
original=st.trials[0]
zref=st.zref
fixed=st.base
controls=[zref,base,vote,mean,fixed,original,style]
spec={zref:('plain',0),base:('plain',0),vote:('plain',15),mean:('mean',0),fixed:('fixed',0),original:('dyn20',0),style:('dyn25',0)}
def add(n,tag,clock,cap):
    k=f'Z8.J{n:02d}-{tag}@0.1.0'
    spec[k]=(clock,cap)
    return k
j1=add(1,'vote-style25','dyn25',15)
j2=add(2,'mean-style25','mix50',0)
j3=add(3,'vote-mean-style25','mix50',15)
primary=[j1,j2,j3]
neighbors={
 j1:[add(1,'cap'+str(c),'dyn25',c)for c in (12,18)]+[add(1,'center'+str(n),'dyn'+str(n),15)for n in (16,20)],
 j2:[add(2,'blend'+str(n),'mix'+str(n),0)for n in (25,75)]+[add(2,'center20','mix20c',0)],
 j3:[add(3,'blend'+str(n),'mix'+str(n),15)for n in (25,75)]+[add(3,'cap'+str(c),'mix50',c)for c in (12,18)]+[add(3,'center20','mix20c',15)]}
other=[add(4,'vote-fixed20','fixed',15),add(5,'vote-mean','mean',15),add(6,'vote-fixed25','fixed25',15)]
family=[k for k in spec if k not in controls]
conditions=['normal','delay','thin','cross5','half','stuck']
cfg={k:dict(du.cfg[vote],cap=cap/100.)for k,(cl,cap)in spec.items()}
def load_targets(c):
    def fetch(folder):
        with np.load(folder/f'{c}_targets.npz')as z:
            assert z['dates'].tolist()==du.dates
            return dict(zip(z['keys'].tolist(),z['targets']))
    style0=fetch(st.out);cycle=fetch(cyc.out);pct=fetch(st.pct.root)
    P=st.diagnostic.load()
    cuts=[r['cut']for r in data(st.arc.out,c+'_frames')][:len(du.dates)]
    assert all(x<=y for x,y in zip(cuts,du.dates))
    b=pct[st.old314];S=cyc.gen(P,cuts,cyc.params[mean])[0]
    out=dict(plain=du.clock[c][0],mean=cycle[mean],fixed=style0[fixed])
    np.testing.assert_array_equal(st.alloc.generate(b,S,'redirect',.35),out['mean'])
    for key,par in st.params.items():
        if par['n']!=355 or par['delay']:continue
        n=par['center'];D=st.logic.build(P,cuts,st.diagnostic.syms,par)[0]
        np.testing.assert_array_equal(st.alloc.generate(b,D,'redirect',.35),style0[key])
        out['dyn'+str(n)]=style0[key]
        if n not in (20,25):continue
        for a in ([25,50,75] if n==25 else [50]):
            mix=(1.-a/100)*S+a/100*D
            name='mix'+str(a) if n==25 else 'mix20c'
            out[name]=st.alloc.generate(b,mix,'redirect',.35)
            size=1053
            if a==50:
                sub={s:{d:v for d,v in vals.items() if d<=cuts[size-1]}for s,vals in P.items()}
                D0=st.logic.build(sub,cuts[:size],st.diagnostic.syms,par)[0]
                S0=cyc.gen(sub,cuts[:size],cyc.params[mean])[0]
                np.testing.assert_allclose(st.alloc.generate(b[:size],(D0+S0)/2,'redirect',.35),out[name][:size],atol=1e-12,rtol=0)
    out['fixed25']=st.alloc.generate(b,st.alloc.score(P,cuts,st.diagnostic.syms,25),'redirect',.35)
    for k,v in out.items():
        if k=='plain':continue
        np.testing.assert_array_equal(v[:,[0,4,5,6]],b[:,[0,4,5,6]])
        assert np.all(v[b==0]==0) and np.all(v[:,1:4].sum(1)<=b[:,1:4].sum(1)+1e-9)
    return out

def prepare():
    du.prepare()
    for c in cost:
        du.control[c]=load_targets(c)
    return {k:getattr(du,k) for k in ('dates','ds','ctx','clock','turn7','books','riskbook','volumes','control')}
def boot(state):
    du.boot(state)
def setup(c,keys,sl=None,alternative=None):
    bb={};rb={}
    for k in set(keys):
        ref=du.core if k==zref else vote
        par=dict(du.riskbook[c][ref],pace=cfg[k],quote=du.Q)
        book=du.books[c][ref]
        if alternative is not None and k!=zref:book=alternative
        if sl is not None:
            syms,v,a,b,y,e,g=book
            par['scale']=par['scale'][sl]
            if 'allocation' in par:par['allocation']=par['allocation'][sl]
            book=(syms,[t[sl] for t in v] if par['dual'] else v[sl],a[sl],b,y[sl],e,g)
        bb[k]=book;rb[k]=par
    return bb,rb

def engine(c,k,case='normal',schedule=None,native=None,alt=None):
    keys=[];active=k
    for i in range(len(du.dates)):
        active=(schedule or {}).get(i,active);keys.append(active)
    late=case=='delay'
    if not schedule:target=du.control[c][spec[k][0]]
    else:target=np.stack([du.control[c][spec[h][0]][i] for i,h in enumerate(keys)])
    if late:target=np.vstack((target[:1],target[:-1]))
    sl=None;venue=None;seed=100000.;series=du.market
    ds=du.dates;vol=du.volumes;semi=du.clock[c][1];ctx=du.ctx[c,'funded']
    if native:
        sl,ds,series,ctx,venue,seed=native
        keys=keys[sl];target=target[sl];vol=vol[sl];semi=None
    if late:vol=np.concatenate([vol[:1],vol[:-1]],axis=0)
    bb,rb=setup(c,keys,sl,alt)
    alloc,tr=locally(du.budget_bind,cfg=cfg)(ctx,k,bb,rb,None,case,schedule=schedule,trace=True,venue=venue)
    if k==zref:
        alloc,tr=du.guard.bind(ctx,k,bb,rb,late=late,trace=True)
    use345=jt.joint(jt.lead)
    def quote(*args):
        j=len(tr.rows)-1
        return (quotes.choose if spec[keys[j]][0]=='plain' else use345)(*args)
    fn=locally(du.settled.replay,pricing=SimpleNamespace(REF=quotes.REF,choose=quote))
    a=fn(series,ds,target,semi,ctx.fee,du.core,allocation=alloc,full=True,seed=seed,vols=vol,delayed=late,
         tag=case if case in ('half','stuck')else 'normal',stressmode=case)
    vals=lambda n:np.array([q[n] for q in tr.rows])
    nav=a['nav'];flows=a['flows']
    np.testing.assert_allclose(flows[:,2]+flows[:,3],nav[:-1],rtol=1e-12)
    np.testing.assert_allclose(a['legs'].sum(1),np.diff(nav),atol=1e-5,rtol=0)
    assert np.min(nav)>0 and max(vals('slots'))<=3 and np.all(vals('reserve')+1e-9>=vals('prior'))
    if native:return a,tr.rows
    third=vals('turn');semi=(1.-vals('reserve'))*vals('vratio')*du.turn7[c]+vals('resize')
    ct=np.add.reduceat(a['turn'],ctx.ix[:-1])
    return SimpleNamespace(nav=nav,calendar=a['calendar'],turn=ct+semi+third,crypto_turn=ct,v7turn=semi,third_turn=third,
        gross=a['gross'],exp=np.r_[0.,vals('actual_usd')/nav[1:]],reserve=np.r_[0.,vals('reserve')],trace=tr.rows,source=a,intent=target)
def reference(k,c):
    if k==zref:
        with np.load(st.root/f'Z3_{c}.npz')as z:
            i=z['keys'].tolist().index(k)
            return z['nav'][:,i],z['cal'][:,i]
    if k in (base,vote):
        with np.load(du.root/f'funded_{c}.npz')as z:
            i=z['keys'].tolist().index(k)
            return z['nav'][:,i],z['cal'][:,i]
    folder=st.out if k in [style,original,fixed] else cyc.out if k==mean else st.root
    rows=data(folder,'metrics')
    i=next(i for i,t in enumerate(rows) if t['cost']==c and t['mode']==('Z3' if k==zref else 'funded') and t['key']==k and t['scenario']=='normal')
    with np.load(folder/'paths.npz')as z:
        if len(z['nav'])!=len(rows):i=z['index'].tolist().index(i)
        return z['nav'][i],z['cal'][i]
def preflight():
    state=prepare();boot(state)
    for k in controls:
        y=engine('main',k);n,t=reference(k,'main')
        print(k,round(y.nav[-1],3),round(n[-1],3),max(abs(y.nav/n-1)),flush=True)
if __name__=='__main__':preflight()
