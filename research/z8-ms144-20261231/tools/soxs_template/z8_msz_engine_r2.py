"""MS69 isolated ledger adapter. Original settlement, no production changes."""
from .z8_msz_design import *
from . import z8_msz_capital as cap
from .z8_msw_proof_r2 import same
from .z8_msv_validate import record

class PrefixDone(Exception):pass

@lru_cache(None)
def inputs(c):return eng.load(I/f'{c}.npz')

@lru_cache(None)
def roster(ex):
    px,off=rt.panel()
    return {i:cap.winner(px[off+i-105],px[off+i],ex)for i,day in enumerate(rt.ds)
            if not i or day[:7]!=rt.ds[i-1][:7]}

def route(i,which,day):
    return which[max(0,i-int(day=='single'))]

def engine(c,case,rule,sim,scale,with_tilt,changes,logs):
    choices=selected
    n=94 if case=='native'else 1300
    offset=1300-n
    stop=LAUNCH-CUT
    refgoal=[];short=not with_tilt
    class Day(rt.motor.Gate):
        last_claim=None
        hits=0
        pace=staticmethod(cap.paced)
        def start(self,i,total,snap,common):
            nonlocal need
            if short and i==stop:raise PrefixDone
            super().start(i,total,snap,common)
            if self.last_claim is not None and choices[i].days==3 and self.last_claim.older is None:
                self.last_claim=self.last_claim._replace(older=np.zeros_like(common))
            self.last_claim,need=cap.demand(self.last_claim,common,self.pos,self.pending,choices[i].days)
        def apply(self,i,raw,share,r,common,fv):
            value=super().apply(i,raw,share,r,common,fv)
            if short:
                total=r['equity']
                refgoal.append(common[:4].copy()*(total-total*r['reserve'])/S)
            return value
    need=0.
    def month(keys,scene,unused):
        slots=roster(scene=='exOil')
        class Face:
            leverage=1.5 if scene=='single' else 1.
            def __init__(self,*args):self.slot=slots[max(t for t in slots if t<=offset)]
            def decide(self,i,old3,capacity,ceiling,bank,pnl,*unused):
                assert capacity<=ceiling+1.e-10
                self.slot=slots.get(i,self.slot)
                x,cash=cap.request(self.slot,capacity,old3,need)
                self.info=dict(winner=rt.assets[self.slot]if self.slot>=0 else 'CASH',hot=False,cut=0.,pause=False,
                    returning=int(cash>0),refund=cash,growth=0.,rotation=0.,filled=0.,short=0.,bank=bank,profit=pnl)
                return x
        return Face
    bank=inputs(c);req=bank['02'].copy();brake=bank['voriginal'].copy()
    for i,setting in enumerate(choices):
        idx=offset+i
        req[idx]=bank[setting.crypto][idx]
        brake[idx]=bank['v'+setting.brake][idx]
    if not with_tilt:req=eng.inp(c)['base']
    # Native history starts at a carried monthly winner rather than reselecting.
    handler=NS(motor=NS(Gate=Day,allocate=rt.motor.allocate),isolated=rt.isolated)
    fn=m.d.locally(h.form(brake),rt=handler,policy=month)
    try:
        value=fn(c,case,scale,req,eng.leg(c,'live'),['price']*1301,['clip'if with_tilt else'base']*1301,sim)
    except PrefixDone:
        assert short and len(refgoal)==stop
        logs.append(len(refgoal))
        return dict(goal=np.stack(refgoal))
    assert not short
    logs.append(n)
    return value

def hooks(c,choices,scene):
    original=inspect.getsource
    used=[0,0,0]
    def wrap(fn):
        t=original(fn)
        if fn.__name__=='bind' and 'prevlegs=np.zeros(7);locked=np.zeros(2)'in t and 'desired=par' in t:
            # The actual 304-limit family never consults the alternate migration state.
            used[0]+=1
            start=t.index('    active=np.ones(2)')
            end=t.index('    rows=[]',start)
            t=t[:start]+'    granted=np.zeros(2);prevnom=np.zeros(2)\n'+t[end:]
            t=t.replace(',active,granted,prevnom,prevlegs,locked,last_leader,last_move',',granted,prevnom')
            t=t.replace('        history.append(cap)',"        history.append(cap);del history[:-max(1,par['life'])]")
            l=t.index("        if plan in par['off']")
            r=t.index('        allowed=np.minimum(1.,proposed)',l)
            t=t[:l]+"""        spec=par['pace']
        assert spec['reset'] and not spec['move'] and not spec['hold'] and not spec.get('bounded')
        assert spec['rise']==spec['nominal']==.05
        W=abs(common)*(1.-reserve)
        gross=np.array([sum(W[:4]),sum(W[4:])])
        proposed,before_cap=gate.pace(gross,granted,prevnom,desired)
        stored=used=np.zeros(2)
"""+t[r:]
            t=t.replace('        prevlegs=common.copy()\n        locked=np.maximum(used,granted)\n','')
            t=t.replace('preC=active[0],preV=active[1]','preC=proposed[0],preV=proposed[1]')
            assert 'prevlegs'not in t
        if fn.__name__=='budget_bind' and "if p['vote']:"in t:
            used[1]+=1
            l=t.index("                if p['vote']:");r=t.index("                inc=p['cap']",l)
            flags=tuple(q.long_only for q in choices)
            how='True'if all(flags)else 'False'if not any(flags)else repr(flags)+'[i]'
            t=t[:l]+f"""                assert p['vote']
                votes=(r>.5)+.5*(r==.5)
                frac=votes[-1] if {how} else np.mean(votes[::2])
"""+t[r:]
        if fn is proxy.bank and any(q.long_only for q in choices):
            used[2]+=1
            flags=(False,)*j.start+tuple(v.long_only for v in choices)
            needle="        vote[i]=np.mean([float(z>.5)+.5*float(z==.5) for z in ratios])"
            assert t.count(needle)==1
            t=t.replace(needle,needle+f"\n        if i<{len(flags)} and {flags!r}[i]:vote[i]=float(ratios[-1]>.5)+.5*float(ratios[-1]==.5)")
        return t
    return wrap,used

def late(c,k,scene='normal',scale=None,route=None):
    n=94 if scene=='native'else 1300
    cfg=models[k]
    choices=([cfg]*n if route is None else route)
    impl=m.d.locally(engine,selected=choices)
    step=m.d.locally(adapter.late,base=NS(engine=impl,late=base.late),permission=cap.permit)
    wrap,hit=hooks(c,choices,scene)
    with patch.object(inspect,'getsource',wrap):
        x,t=step(c,cfg,s=scene,scale=scale,schedule=choices)
    assert hit[0] and hit[1],hit
    return x,t

def early(c,k,scale=None,route=None):
    cfg=models[k];choices=route if route is not None else [cfg]*CUT
    class Cold:
        rule=run0.spec['29']
        def __init__(self,*args):self.i=0;self.claim=None
        def observe(self,plan,held,pending,_):
            if self.claim is not None and choices[self.i].days==3 and self.claim.older is None:
                self.claim=self.claim._replace(older=np.zeros_like(plan))
            self.claim,self.cash=cap.demand(self.claim,plan,held,pending,choices[self.i].days)
            self.i+=1
        def release(self,goal,held,limit):
            ids=np.flatnonzero(goal)
            assert len(ids)<=1
            chosen=int(ids[0])if len(ids)else -1
            out,self.cash=cap.request(chosen,goal[chosen] if chosen>=0 else 0.,held,self.cash)
            return out
    r0=NS(**(vars(run0)|dict(Demand=Cold)))
    fn=m.d.locally(adapter.early,permission=cap.permit,run0=r0)
    wrap,hit=hooks(c,choices,'early')
    with patch.object(inspect,'getsource',wrap):
        y,t=fn(c,cfg,scale,choices)
    if any(q.long_only for q in choices):assert hit[2]
    return y,t

def full(c,k,scale=None,route=None):
    x,t=late(c,k,scale=scale,route=None if route is None else route[CUT:])
    y,t['early']=early(c,k,scale,None if route is None else route[:CUT])
    return eng.join(x,y),x,t
