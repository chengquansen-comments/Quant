"""Research replay adapter for the three SV44-live subaccounts. Only simulation inputs."""
from . import z8_msv_ledger_r1 as m,z8_msy_math as funcs
from .z8_mtk_rule import Rule,Short,boost
from unittest.mock import patch
from functools import lru_cache
import numpy as np
@lru_cache(None)
def innerlib():
    r=m.source();r.setup()
    return r
def inside(c,route,scenario='normal'):
    r=innerlib();r.sv.stock.clear()
    cls=r.sv.Lean;original=cls.short
    part=r.sv.eng.v5.limit.short_leg
    old=part.local_variant
    take=r.sv.old.extract;gear=r.sv.setgear
    memory={};known={};decisions=[];samples=[];over=[];clock={}
    ds=list(r.ds)
    assert len(route)==1300
    schedule=dict(zip(ds,route+[route[-1]]))
    def capture(sample,layout):
        samples.append((sample,layout));return take(sample,layout)
    def witness(g,d,fills):
        known[g,d]=sum(-v['signed_quantity']*v['price']for v in fills)
    def bridge(fn,src,body,extra):
        if 'pending = change(' in body:
            assert body.count('pending = change(')==1
            body=body.replace('            pending = change(','''            witness(gauge,day,filled)
            pending = change(''')
            return old(fn,src,body,dict(extra,witness=witness))
        return old(fn,src,body,extra)
    def request(self,g,d,shares,nav,px,last,pending,actual,*a,**kw):
        out=original(self,g,d,shares,nav,px,last,pending,actual,*a,**kw)
        account=memory.setdefault(g,Short())
        account.update(shares,known[g,d],actual,px)
        if d not in schedule:return out
        i=r.sv.a.ids[d];wait=bool(self.wait[g])
        old_order=out and out.get('first_signal',out['signal_date'])!=d
        if not out or old_order or out['quantity']<=0:
            reason='carry' if old_order else ('exit'if out else ('drift'if shares and not actual else 'other'))
            clock[g,d]=reason
            return out
        q=out['quantity']
        if out['reason']!='REFILL':
            clock[g,d]='explicit';return out
        kind='restore'if wait else 'ordinary'
        clock[g,d]=kind
        amount,profit,pull,weak,again=account.decide(schedule[d],i,wait,q,px,nav)
        decisions.append(dict(gauge=g,day=d,role=kind,shares=shares,nav=nav,px=px,basis=account.basis,
                     pnl=profit,pull=pull,weak=int(weak),repeat=int(again),request=q,approved=amount,
                     fraction=(q-amount)*px/nav,changed=int(q>amount+1.e-12)))
        if q==amount:return out
        return dict(out,quantity=amount)
    def outer(*args):
        values=gear(*args)
        prior=1.
        for d in ds:
            v=values[d]
            used=boost(schedule[d],v,prior,r.signal[d]['SMH'])
            over.append(dict(day=d,base=v,used=used,prior=prior,changed=int(v!=used)))
            prior=v;values[d]=used
        return values
    with patch.object(part,'local_variant',bridge),patch.object(cls,'short',request),patch.object(r.sv.old,'extract',capture),patch.object(r.sv,'setgear',outer):
        # The archived loader calls a function with cloned globals. Bind its policy and gear explicitly.
        with patch.object(r,'oldfn',r.sv.bind(r.oldfn,setgear=outer)):
            result=r.runone(c,'SV44-live',scenario)
    assert len(samples)==1 and len(over)==1301 and len(clock)==2602
    (book,union,market,orders,levels,short,long),layout=samples[-1]
    assert layout==(('short','SOXX'),('short','SMH'),('long','SMH'))
    leg=[*short['short_series'],long['new_long']['SMH']['ledger']]
    x=result['x'];assert np.array_equal(result['dates'],ds)
    split=[];records=[];routes=[];bydate={o['date']:o['asset'] for o in orders if o['leg']=='long'}
    for i,(t,d) in enumerate(zip(ds,ds[1:])):
        row=market[d];u=x[i+1];v=x[i]
        pre=np.array([v[7]*row['prior_units'][b]*(item[d]['before_open']-item[t]['nav'])for b,item in enumerate(leg)])
        post=np.array([u[7]*row['units'][b]*(item[d]['nav']-item[d]['before_open'])for b,item in enumerate(leg)])
        shared=u[7]*(row['after_group']-row['before_open'])-u[5]
        split.append(np.r_[pre,-u[6],post,shared])
        assets={q for q in [leg[2][t]['asset'],leg[2][d]['open_asset'],leg[2][d]['asset'],bydate.get(d)]if q}
        assert len(assets)<=1
        routes.append(['SOXS','SOXL','SPY',None].index(next(iter(assets),None)))
    for o in orders:
        if not ds[0]<o['date']<=ds[-1]:continue
        records.append(dict(signal=o['signal_date'],day=o['date'],account=o['leg']+'-'+o['gauge'],asset=o['asset'],filled=sum(v['signed_quantity']for v in o['fills']),rest=o.get('remaining',''),fee=sum(v['fee']for v in o['fills']),reason=o.get('reason',''),fills=len(o['fills'])))
    parts=np.asarray(split)
    np.testing.assert_allclose(parts[:,:4].sum(1),x[1:,1]-x[:-1,0],atol=2.e-10)
    np.testing.assert_allclose(parts[:,4:].sum(1),x[1:,0]-x[1:,1],atol=2.e-10)
    with np.load(m.m.linked/'paths.npz')as z0:share=z0[c+'share']
    table={(q['day'],q['clock']=='open'):float(q['target'])for q in m.m.data(m.m.linked,'clock')if q['cost']==c}
    gap=np.r_[0,x[1:,3]*x[:-1,7]/x[1:,7]*(1-x[1:,5]/x[1:,1])]
    qty=1.;cash=0.;pnl=[];capital=[];pos=[]
    for i,d in enumerate(ds):
        before=qty;charge=0.
        for op in (True,False):
            if (d,op)in table:
                px=x[i,int(op)];amt,cash,turn,fee=m.m.fund(qty*px,cash,table[d,op],gap[i]if op else x[i,2],m.m.d.du.u.COST[c])
                qty=amt/px;charge+=fee
            if op:after=qty
        nav=qty*x[i,0]+cash
        if i:pnl.append(np.r_[parts[i-1,:4]*before,parts[i-1,4:]*after,-charge]*(share[i-1]*1.05/last))
        last=nav;capital.append(nav);pos.append(result['e'][i]*qty*x[i,0]/nav)
    w,returns=original_targets(c,x,result['e'],share,capital,pos)
    net=np.stack(pnl)
    np.testing.assert_allclose(net.sum(1),returns,atol=2.e-11)
    components=np.zeros((1300,4));components[:,0]=net[:,[0,1,4,5]].sum(1)
    components[np.arange(1300),np.asarray(routes)]+=net[:,2]+net[:,6]
    components[:,3]+=net[:,3]+net[:,7]+net[:,8]
    np.testing.assert_allclose(components.sum(1),returns,atol=2.e-11)
    timing=np.array([[clock[g,d] for g in ('SOXX','SMH')]for d in ds])
    data=dict(w=w,ret=returns,net=net,parts=components,brake=funcs.slope_brake(x[:,0],False,True),route=np.array(routes),timing=timing,**result)
    return data,decisions,over,records
def original_targets(c,x,e,share,nav,pos):
    with np.load(m.m.linked/'paths.npz')as z0:w=z0[c+'raw'];g=z0[c+'ratio']
    current=np.array(pos)*share[:,None]*1.05
    with np.load(m.m.F/f'{c}.npz')as z1:
        need=(abs(z1['reference'])<1.e-11)&(abs(e)>1.e-10)
        proposed=current*z1['allow'];prev=z1['prior']
        keep=np.where(proposed*prev>0,np.sign(proposed)*np.minimum(abs(proposed),abs(prev)),0.)
        gnew=keep+z1['pace'][:,None]*(proposed-keep)
        w[:,4:]=np.where(need,gnew,current*g)
        assert np.max(abs(w[:,4:])-abs(current))<=1.e-9
    nav=np.array(nav)
    return w,np.diff(nav)/nav[:-1]*share[:-1]*1.05
