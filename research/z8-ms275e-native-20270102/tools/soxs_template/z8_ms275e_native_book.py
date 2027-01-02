"""Exchange/child-strategy adapter for the fixed MS275E comparison. No reference ledger is used to decide."""
import sys
sys.setrecursionlimit(max(sys.getrecursionlimit(),6000))
import inspect
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch
from collections import deque
import numpy as np
from . import z8_muq_book_r1 as u,z8_msupr_intraday as intra
from .z8_muq_base import engine,funds,soft,gate,paceRule,S,N,cut,dates

def run(c,port):
    from . import z8_ms275e_native_book as own
    n=N-cut
    f=u.features(c);w=f['base'].copy()
    actor=engine.a.F.Allocation;selector=engine.a.F.Combined;cls=engine.motor.Gate
    policy=engine.a.policy;inventory=funds.stock.Inventory
    close0=inventory.close;plan0=actor.permission;source=inspect.getsource
    choose0=selector.decide;return0=selector.adjust
    claim0=soft.claim;room0=policy.room
    snapshot0=actor.snapshot;price=engine.a.risk_fn(S)
    capture0=intra.capture
    venue=engine.a.z.engine9.Layer
    execute0=venue.execute;row0=venue.row
    ctx=SimpleNamespace(ready=False,credit=deque(maxlen=5),hist=deque(maxlen=22),down=deque(maxlen=5))
    ctx.semi={};ctx.third={};ctx.debit={}
    ctx.proxy=[]
    def proxy_interval(held,qty,fx,ratio):
        ctx.proxy.append((held.copy(),qty.copy(),fx.copy(),ratio.copy()))
    def execute(self,i,eq,d,q,units,cl,op,sold,buys):
        value=execute0(self,i,eq,d,q,units,cl,op,sold,buys)
        ctx.third[i]=dict(Commission=float(d.fee),Funding=float(self.funding),
           Legs=[dict(Old=float(q.get(k,0.)),Units=units[k],Prior=cl[k],Open=op[k],Close=d.cl[k][i+1])for k in units])
        return value
    def account_row(self,i,recipe,old,row,target,units,cl,op,d):
        ctx.third[i].update(Financing=row['carry_cost'],ResizeFee=row['equity']*row['resize']*d.fee)
        return row0(self,i,recipe,old,row,target,units,cl,op,d)
    def subscribe(i,parts,initial,mult,beta,goal):
        ctx.semi[i]=dict(Parts=parts.copy(),Factors=beta.copy(),Exposure=goal.copy(),Capital=initial,Multiplier=mult)
    def debit(i,cur,before):
        ctx.debit[i]=dict(Debit=cur,Before=before[4:].copy())
    mix=np.zeros((n,3,4));sales=np.zeros((n,3));details=np.zeros((n,13))
    def capture(y):
        ctx.observed=capture0(y)
        ctx.orders=y.source['orders']
        ctx.ledger=y.source['ledger']
        return ctx.observed
    def close(self,*args,**kw):
        v=close0(self,*args,**kw);ctx.stock=self
        if len(self.data)==1 and port.count:
            # The upstream two-asset reference is a separate prefix simulation.
            # Never inherit its account, pending fills or permission state.
            port.restart_prefix(c)
            ctx.ready=False;ctx.credit.clear();ctx.hist.clear();ctx.down.clear()
        return v
    def hook(fn):
        text=source(fn)
        flag='        cc=intraday+(ratio-fx)@qty'
        if fn.__name__=='simulate' and flag in text:
            text=text.replace(flag,'        from tools.soxs_template.z8_ms275e_native_book import proxy_input\n        proxy_input(held[:4],qty,fx,ratio)\n'+flag)
        token0='            delta=impact(self.beta,self.original,parts[i])*leverage*initial*mult'
        if fn.__name__=='late' and token0 in text:
            text=text.replace(token0,'            from tools.soxs_template.z8_ms275e_native_book import subscription\n            subscription(i,parts[i],initial,mult,self.beta,self.original)\n'+token0)
            mark='            debit=1.-(1.-cur)*self.beta'
            assert text.count(mark)==1
            text=text.replace(mark,'            from tools.soxs_template.z8_ms275e_native_book import charge\n            charge(i,cur,before)\n'+mark)
        token='        room=sleeve.live_room(carry,prev_core,common,d.room[i])'
        if fn.__name__=='budget_bind'and token in text:
            assert text.count(token)==1
            text=text.replace(token,'        from tools.soxs_template.z8_ms275e_native_book import adjust\n        adjust(i,total,common,carry)\n'+token)
        tok='                    vol=np.where(bars[:,1]<limit'
        if fn.__name__=='replay' and tok in text and 'category=' in text:
            i=text.index(tok);end=text.index('                        queue.setdefault(',i)
            assert 'np.flatnonzero(vol*participation' in text[i:end]
            # Keep the J30 observer's loop anchor. Only Go determines executable offsets and lots.
            # Use the original volume observer for J30 diagnostics. The Go matching
            # engine receives all bars, independent of this observer.
            text=text[:text.index('\n',i)+1]+('                    from tools.soxs_template.z8_ms275e_native_book import match_native\n'
                '                    native_parts=dict(match_native(begin,j,buy,limit,lot[j],remain,participation,bars))\n'
                '                    for h in np.flatnonzero(vol*participation>=lot[j]):\n'
                '                        if h not in native_parts:continue\n'
                '                        amount=native_parts[h]\n')+text[end:]
        return text
    def adjust0(i,total,common,carry):
        assert len(ctx.stock.data)==i+1 and abs(total-S)<1e-6
        ctx.i=i;ctx.ready=True
        snap=ctx.stock.data[i]
        row=snap[:,1:4];h=row[0]*row[1]/total;pl=row[4]/total
        b=common[1:4].copy();ref=w[cut+i,1:]
        old=(w[cut+i-1,1:]*1.075>1.e-10) if i else np.zeros(3,bool)
        d=b*np.divide(f['demand'][cut+i,1:]*1.075,ref*1.075,out=np.ones_like(b),where=ref>1.e-10)
        out=port.basket(dates[cut+i],dates[cut+i-1] if i else '',b,d,h,pl,f['ok'][i],old,f['panel'][i],f['eff'][i],f['mean'][i])
        ctx.wood=out['Wood'];common[1:4]=out['Target'];ctx.common=common.copy()
        ctx.profit=bool(np.any(common[4:]*snap[0,4:]>0.) and float(sum(snap[4,4:]))/total>0.)
        mix[i]=np.column_stack((b,ctx.wood,out['Pre'],out['Target']))
    def claim(state,plan,held,pending,days=3):
        if not ctx.ready:return claim0(state,plan,held,pending,days)
        ctx.ready=False;real=plan.copy();real[1:4]=ctx.wood
        ctx.gap=paceRule.gap(plan,held,pending)
        return claim0(state,real,held,pending,days)
    def snapshot(self,i,total,snap):
        out=snapshot0(self,i,total,snap)
        assert i==ctx.i and len(ctx.stock.pnls)==i
        values=gate.evidence(ctx.stock.data[i-1],snap,self.water.prev[2][:4],price) if i else np.zeros(4)
        ctx.credit.append(values[2:4])
        ctx.hist.append(ctx.stock.pnls[-1] if i else np.zeros(2))
        ctx.weak=now=0.
        if i>=22:
            z0=np.asarray(ctx.hist);rms=np.maximum(1.e-12,np.mean(z0[:-1]**2,axis=0)**.5)
            now=min(1.,max(0.,min(-z0[-1]/rms)))
            ctx.weak=min(1.,max(0.,-z0[-5:,1].sum()/(rms[1]*5**.5)))
        ctx.down.append(now)
        ctx.sync=max(v*(1.-j/5.)for j,v in enumerate(reversed(ctx.down)))
        ctx.snap=snap
        return out
    def decision(self,i,raw0,old,recipe,cap):
        target=choose0(self,i,raw0,old,recipe,cap);a=ctx.snap
        target,detail=port.recall(target,old,ctx.common*(1.-sum(old)),a[0]*a[1]/S,abs(a[7])/S)
        if sum(detail[1:])>1.e-12:
            self.log[-1]['after']=sum(target);self.track[-1]['order']=sum(target)
        return target
    def release(self,i,prior,deploy,eq,cap,reserve,passive):
        before=return0(self,i,prior,deploy,eq,cap,reserve,passive)
        back=port.release(before,ctx.gap);free=before-back
        assert free>=-1.e-9 and reserve+free>=max(prior,min(cap,deploy/eq))-1.e-8
        if back>0.:self.track[-1].update(reserve=reserve+free,back=self.track[-1]['back']+back)
        return free
    def room(*args):
        ctx.args=args
        return room0(*args)
    def approve(spec,r,trend,baseline,space):
        ans=port.grant(r,trend,baseline,space,ctx.profit,ctx.credit,ctx.weak,ctx.sync,S,ctx.args)
        details[ctx.i]=ans['Offer']
        return np.asarray(ans['Enhanced']),ans['Feature']
    def permit(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net):
        regular,beta,info=plan0(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net)
        i=ctx.i;assert i==memory[0]
        tape=ctx.stock.data;snap=tape[i][:,1:4];px=snap[1]/S;amt=snap[0]*px
        eff=f['eff'][i]
        repair=(eff[:,0]>0.)&(px>tape[i-1][1,1:4]/S)&(tape[i-1][0,1:4]>1.e-10) if i else np.zeros(3,bool)
        regular=regular.copy()
        regular[1:4]=port.protect(w[cut+i,1:]*1.075,regular[1:4],amt,px,snap[5]/S,snap[4]/S,f['diag'][i],eff,repair,f['eff'][i-1,:,0] if i else np.zeros(3))
        self.water.prev=(*self.water.prev[:2],regular.copy())
        sales[i]=port.state['Sold']
        return regular,beta,info
    with ExitStack()as stack:
        stack.enter_context(patch.object(own,'adjust',adjust0,create=True))
        stack.enter_context(patch.object(venue,'execute',execute))
        stack.enter_context(patch.object(venue,'row',account_row))
        stack.enter_context(patch.object(own,'subscription',subscribe,create=True))
        stack.enter_context(patch.object(own,'charge',debit,create=True))
        stack.enter_context(patch.object(own,'proxy_input',proxy_interval,create=True))
        stack.enter_context(patch.object(own,'match_native',port.match,create=True))
        for obj,name,fn in [(intra,'capture',capture),(inventory,'close',close),(actor,'snapshot',snapshot),(selector,'decide',decision),(policy,'room',room),(policy,'permit',approve),(actor,'permission',permit),(selector,'adjust',release),(soft,'claim',claim),(inspect,'getsource',hook)]:
            stack.enter_context(patch.object(obj,name,fn))
        x,mm=engine.replay(c,w,1.075,'normal',True,False,np.zeros(N+1))
    assert port.count==5*n and port.matches>0,(port.count,port.matches)
    x.update(mix=mix,sales=sales,transfer=details)
    return x,mm,ctx
