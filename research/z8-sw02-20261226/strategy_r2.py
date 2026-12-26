"""SW02. Isolated research adapter. Keep the registered ledgers and engines immutable."""
from pathlib import Path
from types import SimpleNamespace as NS
import sys, json, inspect, csv
sys.path.insert(0,str(Path.cwd()))
sys.setrecursionlimit(max(5000,sys.getrecursionlimit()))
from tools.soxs_template import z8_wx01_ledger as wx, z8_jmix as jm, z8_j31_verify as v31
from tools.soxs_template import z2_robustness as gate
import numpy as np
from functools import lru_cache
f=wx.fixed
du=jm.du
nt=jm.nt
here=Path(__file__).resolve().parent
R=wx.R
panel=R/'z8-cashonly247-input_20261224'
gas=R/'z8-bullion-contract-inputs_20261223'
five=R/'z8-five-inputs_20261224'
alt=R/'z8-transfer258-inputs_20261224'
base=jm.j1
def ident(tag):return 'Z8.SW02-'+tag+'@0.1.0'
joint,water,wood,no,cash,cash0=[ident(t) for t in ['joint','reserve','grow','return','cash-joint','cash-J01']]
neighbors=[ident(t) for t in ['lend65','lend85','confirm4','confirm6']]
oldpool=ident('six')
keys=[base,joint,water,wood,*neighbors,oldpool]
controls=[base,joint,cash,cash0,no]
# enabled reserve discipline, discovery, lending fraction, confirmations, extended universe
design={base:(0,0,1,5,0),joint:(1,1,.75,5,1),water:(1,0,.75,5,0),wood:(0,1,1,5,1),
        no:(0,0,0,5,0),oldpool:(1,1,.75,5,0)}
design.update(dict(zip(neighbors,[(1,1,.65,5,1),(1,1,.85,5,1),(1,1,.75,4,1),(1,1,.75,6,1)])))
costs=['main','stress']
groups=wx.read_json(f.root/'protocol.json')['parameters']['events']
@lru_cache(None)
def prices(sub=()):
    with np.load(panel/'main.npz') as x:
        ds=x['dates'].tolist();px=x['px'];op=x['op'];cl=x['cl'];sy=x['assets'].tolist()
    if sub:
        with np.load(alt/'prices.npz') as a:
            assert a['days'].tolist()==ds
            for j in sub:
                px[:,j]=a['px'][:,j];op[:,j]=a['op'][:,j];cl[:,j]=px[-len(ds):,j];sy[j]=a['assets'][j]
    ix={d:i for i,d in enumerate(ds)}
    g=np.full(len(ds),np.nan);go=np.ones(len(ds))
    for row in wx.data(gas,'daily'):
        if row['symbol']=='NATGASUSDT':
            t=ix[row['day']];g[t]=float(row['close']);go[t]=float(row['open'])
    assert np.isfinite(g).sum()==175
    with np.load(five/'market.npz') as z:
        assert z['days'].tolist()==ds[-95:]
        np.testing.assert_allclose(g[-95:],z['cl'][:,5])
    P=np.c_[px,np.r_[np.full(len(px)-len(ds),np.nan),g]]
    return ds,P,tuple(sy+['NATGAS']),np.c_[cl,np.nan_to_num(g,nan=1.)],np.c_[op,go]

def signal(ds,px,expanded):
    dr=np.diff(np.log(px),axis=0)
    val=[]
    for h in (21,63,126):
        w=np.lib.stride_tricks.sliding_window_view(dr,h,axis=0)[-len(ds):]
        val.append(w.sum(2)/np.sqrt((w*w).sum(2)).clip(1.e-12))
    score=np.stack(val,axis=2)
    score[np.array(ds)<'2026-07-29',6,:]=np.nan
    if not expanded:score[:,6,:]=np.nan
    # Monthly scout. Subsequent closes change permission, never the identity of the selected asset.
    leader=-1;good=bad=0;marks=[]
    for t,day in enumerate(ds):
        if not t or day[:7]!=ds[t-1][:7]:
            valid=np.where(score[t,:,0]>0,score[t,:,0],-np.inf)
            pick=int(valid.argmax()) if valid.max()>0 else -1
            if pick!=leader:good=bad=0
            leader=pick
        row=score[t,leader] if leader>=0 else np.zeros(3)
        good=good+1 if row[0]>0 else 0
        bad=bad+1 if not good else 0
        marks.append((leader,good,bad,*row))
    return np.array(marks),score

@lru_cache(None)
def marks(sub,expanded):
    ds,px,*_=prices(sub)
    return signal(ds,px,expanded)[0]

def grow(old,cap,row,k):
    j,ok,weak,z,u,v=row
    a=np.zeros(7);j=int(j)
    if j<0 or cap<=1e-12:return a
    prior=old[j]
    if weak:
        a[j]=min(cap,max(0.,prior-.025)) if weak==1 else 0.
    else:
        level=1 if ok>=2*k and u>0 and v>0 else .5 if ok>=k and u>0 else 0
        aim=min(cap,max(.01,level*cap*np.tanh(z)))
        if prior<1e-10:aim=min(aim,.01)
        else:aim=min(aim,prior+.025)
        a[j]=aim
    return a

def private_fn(fn,changes,**bindings):
    src=inspect.getsource(fn)
    for before,after in changes:
        assert src.count(before)==(4 if before=='np.zeros(6)' else 1),before
        src=src.replace(before,after)
    env=dict(vars(sys.modules[fn.__module__]),**bindings)
    exec(compile(src,'<SW02 local observer>','exec'),env)
    return env[fn.__name__]

# Bind a local copy of the legacy risk/settlement routine at the three research decisions.
def sleeve(policy):
    return private_fn(du.guard.bind,[
        ('if venue is None else 0.;debit','if venue is None or policy.proxy else 0.;debit'),
        ('if par[\'empty\']:cap=0.',"if par['empty']:cap=0.\n        cap=policy.ceiling(i,cap)"),
        ('raw=goals(old,cap,B,series[i])','raw=policy.select(i,old,cap,B,series[i])'),
        ('reserve+=passive','passive=policy.idle(i,passive)\n        reserve+=passive'),
        ('assert len(universe)==6','assert len(universe) in (6,7)')
    ],policy=policy)

def native_data(c,extend):
    if not hasattr(nt,'tape'):v31.prepare_native()
    ctx=nt.ctx[c];sy=list(nt.assets)
    if not extend:
        fn,fees=nt.exec_fn('liquid')
    else:
        rules=wx.read_json(five/'protocol.json')['parameters']['NATGASUSDT']
        z=nt.venue
        with np.load(five/'market.npz') as q:
            venue=NS(**{k:np.c_[getattr(z,k),q[k][:,5]] for k in ('op','cl','pre')})
            for field in ('step','minimum','maximum'):setattr(venue,field,np.r_[getattr(z,field),rules[field]])
            venue.pay=np.concatenate((z.pay,q['payments'][:,5,:,None]),axis=2)
            venue.tape=np.concatenate((z.tape,q['tape'][:,5,:,None,:,:]),axis=2)
        sy.append('NATGAS')
        ctx=NS(**(vars(ctx)|dict(cl=dict(zip(sy,venue.cl.T)),op=dict(zip(sy,venue.op.T)))))
        maker=private_fn(nt.exec_fn,[('np.zeros(6)','np.zeros(7)'),('range(6)','range(7)')],venue=venue,assets=sy)
        fn,fees=maker('liquid')
    fees[0]=ctx.fee
    return nt.sl,nt.dates,nt.tape,ctx,fn,75000

class Policy:
    def __init__(self,series,call,offset,sub,lag):
        self.series=series;self.call=call;self.offset=offset;self.sub=sub;self.lag=lag
    def param(self,i):return design[self.series[i+self.offset]]
    def ceiling(self,i,cap):
        w,_,fraction,_,_=self.param(i)
        if fraction==0:return 0.
        if w:cap=max(0.,fraction*cap-self.call[max(0,i+self.offset-self.lag)])
        return cap
    def select(self,i,old,cap,B,feature):
        _,pick,_,k,ext=self.param(i)
        if pick:
            row=marks(self.sub,ext)[i+self.offset]
            a=grow(old,cap,row,k)[:len(old)]
        else:
            a=np.zeros(len(old))
            a[:6]=du.guard.goals(old[:6],cap,B,feature)
        # No new opening while a different holding must still be sold.
        if self.param(i)[0] or pick or len(old)>6 and old[6]>1e-10:
            o=np.asarray(old)
            if np.any(o>a+1e-10):a=np.minimum(o,a)
        return a.tolist()
    def idle(self,i,x):return x*.25 if self.param(i)[0] else x

def partial(d,shock):
    # Stress: release only filled inventory. In overlap, admit buys only out of already
    # earmarked capacity. Sale proceeds cannot finance the purchase.
    deferred=set()
    def trade(i,eq,universe,cl,op,old,want,deploy):
        a=np.array([old.get(s,0.) for s in universe])
        b=np.array([want.get(s,0.) for s in universe])
        p=np.array([op[s] for s in universe]);e=np.array([d.cl[s][i+1] for s in universe])
        close=np.array([cl[s] for s in universe]);fee=d.fee
        sell=(a-b).clip(0);buy=(b-a).clip(0)
        mixed=buy.sum()>0 and sell.sum()>0
        if shock=='thirdhalf':
            pending={j for j in np.flatnonzero(sell>0) if j not in deferred}
            for j in pending:sell[j]*=.5
            deferred.clear();deferred.update(pending)
        if shock=='overlap' and buy.sum()>0:sell*=0.
        budget=max(0.,deploy-np.minimum(a,b)@p-(sell@p)*fee)
        if mixed and shock=='overlap':budget=max(0.,max(deploy,a@close)-a@close)
        if np.any(sell>0) and shock=='thirdhalf':buy*=0.
        if np.count_nonzero((a>0)|(buy>0))>3:buy*=0.
        buy*=min(1.,budget/max((buy@p)*(1+fee),1.e-12))
        pos=a+buy-sell
        pl=a*(p-close)+pos*(e-p)-(buy+sell)*p*fee
        return dict(zip(universe,pos)),dict(zip(universe,pl)),(buy+sell)@p,pos@e,dict(confirmed=max(0.,(sell@p)*(1-fee)-(buy@p)*(1+fee)))
    return trade

def run(c,variant,scenario='normal',schedule=None,sub=(),mode='compound',ref=None):
    native=mode=='native';fixed=mode!='compound';size=75000 if fixed else 100000
    ex=variant in (joint,wood,*neighbors) or schedule is not None
    if ref is not None:ex=False
    args=native_data(c,ex) if native else None
    dates=du.dates
    target=du.control[c]['dyn25']
    seq=[];active=variant
    for i in range(len(dates)):
        active=(schedule or {}).get(i,active);seq.append(active)
    gross=np.c_[abs(target[:,:4]).sum(1),abs(target[:,4:]).sum(1)]
    call=np.maximum(0,np.diff(gross,axis=0,prepend=gross[:1])).sum(1)
    offset=(len(dates)-95) if native else 0
    sub=tuple(sub)
    pol=Policy(seq,call,offset,sub,int(scenario=='delay'))
    pol.proxy=not native
    def bind(d,key,books,rb,r0,case,schedule=None,trace=True,venue=None,**kw):
        par=dict(rb[key]);old=books[key]
        sy,series,cap,kind,limits,pre,maxw=old
        d=NS(**vars(d))
        if not native and (ex or sub):
            ds,px,ss,cl,op=prices(sub)
            d.cl=dict(zip(ss,cl.T));d.op=dict(zip(ss,op.T))
            if sub:
                series=du.parent.signals(px[:,:6],ds,1.)[0][195]
                sy=ss[:6]
        if ex:
            sy=tuple(sy)+('NATGAS',);limits=[tuple(q)+(1.,) for q in limits]
        ob={key:(sy,series,cap,kind,limits,pre,maxw)}
        par['scale']=np.ones_like(par['scale'])
        par['shares']=par['shares'][offset:offset+len(d.ds)]
        if ref is not None:
            # A paired, non-invested reserve. Re-test all inventory and margin ceilings.
            par['comparison']=np.c_[np.zeros((len(ref),6)),ref[:,0]]
            par['cash']=True
            par['scale'][:len(ref)]=1+ref[:,1:3]
        if variant==no:par['empty']=par['cash']=True
        if ref is None and scenario in ('thirdhalf','overlap'):venue=partial(d,scenario)
        alg=sleeve(pol) if variant not in (base,cash,cash0,no) or schedule or (ref is None and scenario in ('thirdhalf','overlap')) else du.guard.bind
        cb,tr=alg(d,key,ob,{key:par},late=(case=='delay' and ref is None),trace=True,venue=venue)
        prev=0.
        def alloc(i,eq,held,prev_core,common):
            nonlocal prev
            room=du.sleeve.live_room(held,prev_core,common,d.room[i])
            inc=np.zeros(2)
            if ref is None:
                if room<=1e-10 and prev<=1e-10:
                    v=par['votes'][offset+i-int(i==0 and offset>0)]
                    frac=np.mean((v>.5)+.5*(v==.5))
                    inc=.15*np.array([frac,1-frac])
                par['scale'][i]=1+inc
            else:inc=ref[i,1:3]
            result=cb(i,eq,held,prev_core,common)
            row=alloc.last=cb.last
            row.update(requestC=inc[0],requestV=inc[1])
            prev=row['actual_usd']/eq
            return result
        return alloc,tr
    # The legacy simulator counts real lots, mark-to-market, residual orders and funding.
    sim=f.simulator(size,fixed)
    proxy=NS(**(vars(du)|dict(budget_bind=bind,settled=NS(replay=sim))))
    fn=jm.locally(jm.engine,du=proxy)
    sc='normal' if scenario in ('thirdhalf','overlap') else scenario
    if native:
        a,tr=fn(c,base,sc,native=args)
        y=None
    else:
        y=fn(c,base,sc);a=y.source;tr=y.trace
    nav=a['nav'];cal=a['calendar']
    n=len(tr);idx=du.ctx[c,'funded'].ix if not native else np.array([(jm.date.fromisoformat(t)-jm.date.fromisoformat(nt.dates[0])).days for t in nt.dates])
    eq=np.full(n,float(size)) if fixed else nav[:-1]
    np.testing.assert_allclose(cal[idx],nav,rtol=1.e-10)
    legs=a['raw']/eq[:,None]
    np.testing.assert_allclose(legs.sum(1),np.diff(nav)/nav[:-1],atol=1.e-10)
    b=np.array([[q[name] for name in ('reserve','requestC','requestV','prior','goal','room','idle','actual_usd','confirmed','fee','resize','vratio','cratio','turn')]for q in tr])
    assert np.all(b[:,0]+1e-9>=np.maximum(b[:,3],b[:,4]))
    if variant==no:assert abs(b[:,0]).max()<1e-10
    if ref is not None:
        np.testing.assert_allclose(b[:,0],ref[:,0],atol=1e-10)
        assert np.max(abs(b[:,7]))<1e-9
    b[:,7:10]/=eq[:,None];b[:,10]*=du.ctx[c,'funded'].fee
    chosen=a['chosen']/eq[:,None]
    led=a['ledger']
    px=np.array([led[i-1][6] for i in idx[1:]])
    qty=np.array([led[i-1][5] for i in idx[1:]])
    held=qty*px/eq[:,None]
    if not native:held[:,4:]=chosen[:,4:]
    cols=np.c_[abs(held[:,:4]).sum(1),abs(held[:,4:]).sum(1),b[:,7]]
    # Common signal-price weights for equal-capital recovery comparisons.
    anchor=np.divide(abs(chosen)*eq[:,None],abs(a['goals']),out=px.copy(),where=abs(a['goals'])>1.e-14)
    marked=qty*anchor/eq[:,None]
    if not native:marked[:,4:]=chosen[:,4:]
    preheld=np.zeros((n,7));count=np.zeros(n,int)
    for i,day,factor,tier,e,raw,after,before,request,price,real,plan in a['bounds']:
        if count[i]==0:preheld[i]=real*e/price*anchor[i]/eq[i]
        count[i]+=1
    assert np.all(count>0)
    if not native:preheld[1:,4:]=chosen[:-1,4:]
    fees=np.add.reduceat(np.array([[-v[10],v[9]] for v in led]),idx[:-1])/eq[:,None]
    sy=prices(sub)[2]
    third=np.array([[[q.get(s+'_target',0),q.get(s+'_w',0),q.get(s+'_pnl',0)/q['equity']] for s in sy]for q in tr])
    np.testing.assert_allclose(third[:,:,2].sum(1)-b[:,10],legs[:,2],atol=1e-9)
    fill=np.zeros((n,3,2))
    for z in a['requests']:
        fill[z[0],int(z[2]>=4)]+=[abs(z[6])*z[7],z[8]*z[7]]
    if native:
        fill[:,2]=np.array([[r['request'],r['matched']] for r in tr])
        turn=np.add.reduceat(a['turn'],idx[:-1])+b[:,13]
    else:turn=y.turn
    return dict(nav=nav,cal=cal,legs=legs,gross=cols,book=b,filled=fill,fees=fees,turn=turn,
                target=chosen,marked=marked,start=preheld,third=third,held=held)

