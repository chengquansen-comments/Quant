"""Dedicated JLR96 adapter. The historical valuation and execution engine stays fixed."""
from .z8_jlc_source import *
from . import z8_jpl_study_r2 as adapter
from .z8_jy_cyclefund import Budget as BaseBudget
from unittest.mock import patch

@lru_cache(None)
def coin(c,cr):
    return np.load(C7/f'{c}-{cr}.npz')['w']
@lru_cache(None)
def industry7(c,k):
    return d.locally(industry.__wrapped__,V=V7)(c,k)

class Approval:
    """The only carried V7 decisions are the deferred fraction, recovery flag and net claim."""
    account=BaseBudget.account
    limit=BaseBudget.limit
    def __init__(self,k,late,native,off):
        self.native=native;self.on=True
        self.spec=dict(h=12,semi=31,smooth=True)
        self.old={};self.limits=[];self.rec=[];self.logs=[];self.upper=[]
        self.deferred=0.;self.was_recovering=False
    def start(self,i,total,snap,common):
        self.pos=snap[0]*snap[1]/total;self.pending=snap[7]/total
        self.common=common.copy();self.owed=None
    def third(self,old,tgt,q,cap):
        v=np.asarray(old);x=np.asarray(tgt);booked=abs(v).sum()
        peak=guard.stack(self.pos,self.common*(1-booked))+self.pending
        room=max(0.,(.80-stress34(peak))/coeff34-booked)
        carry=np.minimum(v,x);extra=x-carry
        return carry+extra*min(1.,room/max(sum(extra),1.e-12))
    def apply(self,i,raw,share,r,common,fv):
        assert self.owed is not None and self.owed+1.e-9>=max(r['prior'],r['goal'])
        shadow=self.carry5[4:].copy()
        if i and not self.native:self.carry5[4:]=self.net
        plan=common[4:].copy()*share
        held=self.pos[4:];previous=self.carry5[4:]
        crypto=np.maximum(abs(self.pos[:4]),abs(self.carry5[:4]))+self.pending[:4]
        def pressure(q):
            mass=np.maximum(guard.stack(held,plan*q),guard.stack(previous,plan*q))
            return guard.stress(np.r_[crypto,mass],self.owed)
        keep=np.maximum(np.where(held*plan>0,abs(held),0.),np.where(previous*plan>0,abs(previous),0.))
        floor=min(1.,max(np.divide(keep,abs(plan),out=np.zeros_like(plan),where=abs(plan)>1e-12)))
        before=pressure(1.);ratio=1.;cap=1.-floor
        if before>.95:
            prior=pressure(0.)
            if before>prior+1e-9:
                cap=1.;lo=0.;hi=1.;limit=max(.95,prior+1e-10)
                for _ in range(18):
                    mid=(lo+hi)/2
                    if pressure(mid)>limit:hi=mid
                    else:lo=mid
                ratio=lo
        desire=1.-ratio
        rising=desire<self.deferred-1.e-10
        step=.125 if rising and self.was_recovering else .0625
        self.was_recovering=rising
        self.deferred=min(cap,max(desire,self.deferred-step)) if abs(plan).sum()>1.e-12 else 0.
        q=1.-self.deferred;after=pressure(q) if q<1 else before
        assert 0<=q<=1 and after<=before+1e-8 and (q+1.e-8>=floor or(before>.95 and after<before-1.e-9))
        common[4:]*=q
        self.net=raw[4:]-(plan-plan*q)
        cut=abs(plan).sum()*(1-q)
        self.rec.append(np.r_[i,before,after,floor,ratio,q,crypto,plan,plan*q,held,previous,self.owed,cut])
        self.logs.append([i,0.,0.,0.,0.,0.,0.,self.owed,stress34(raw),self.owed*coeff34,0.,0.,0.,cut,
                          stress34(self.pos)+self.owed*coeff34,self.pending.sum()])
        target=common[4:]*share
        upper=np.maximum(guard.stack(shadow,target),guard.stack(held,target))
        self.upper.append(np.r_[shadow,guard.stress(np.r_[crypto,upper],self.owed),self.net])
        return fv*q
    def remember(self,i,carry,row,common,eq):
        shadow=carry.copy()
        if not self.native:shadow[4:]=self.carry5[4:]*eq
        return BaseBudget.remember(self,i,shadow,row,common,eq)

def play7(c,a,s='normal',scale=None,omit=(),custom=None):
    cr,se,th=a
    ax=adapter.j
    def leg(cost0,mode='normal'):
        w,u=industry7(cost0,se)if custom is None else custom
        w=w.copy();w[:,:4]=coin(cost0,cr)
        return w,u
    def info(cost0):
        raw,px,_=adapter.wood.input0(cost0)
        w=raw.copy();w[:,:4]=coin(cost0,cr)
        return w,px,adapter.wood.rules.state(w[:,1:4],px)
    class Month:
        leverage=1.5
        def __init__(self,*args):self.month=None
        def decide(self,i,old,cap,ceiling,bank,pnl,need,gross,profits):
            feed=ax.inputs();month=feed.dates[i][:7]
            if i==0 or self.month!=month:
                z=feed.score[i]
                self.slot=max((q for q in range(4)if z[q]>0 and not(s=='exOil'and q==3)),key=lambda q:z[q],default=-1)
                self.strength=np.tanh(z[self.slot]) if self.slot>=0 else 0.
                self.month=month
            v=np.zeros(len(old));j=self.slot
            if j>=0:
                mode='score' if any(l<=i<h for l,h in omit)else th
                if mode=='ceiling':v[j]=ceiling
                elif mode=='face':v[j]=min(ceiling,cap)
                else:v[j]=min(ceiling,1.5*cap*self.strength)
            self.info=dict(winner=ax.names[j]if j>=0 else 'CASH',hot=False,cut=0.,pause=False,returning=0,refund=0.,growth=0.,rotation=0.,filled=0.,short=0.,bank=bank,profit=pnl)
            return v
    def source():
        return adapter.wat.source().replace("v=signal['v']if rule==2 else 0.","v=0.")
    proxy=adapter.proxy
    entry=d.locally(adapter.nocap,localguard=ax.localguard,part=ax.part)
    hooks=proxy(ax,first96=SimpleNamespace(Rule=Month),limits=SimpleNamespace(patch=SimpleNamespace(__wrapped__=entry)))
    cfg=adapter.cfg28|{'JY31D':('X109',False,31,1,1.075,10,'')}
    pre=d.locally(adapter.prep34,wood=proxy(adapter.wood,input0=info),newsemi=leg,j=hooks,cfg28=cfg,wat=SimpleNamespace(source=source))
    via=d.locally(adapter.hook,prep34=pre,cfg28=cfg)
    gate=Approval('JLR96',s=='single',s=='native',())
    fn=d.locally(adapter.run34,Budget=lambda *args:gate,prep34=d.locally(adapter.prep5,hook=via))
    getter=inspect.getsource
    def code(f):
        t=getter(f)
        if f is local.nt0.native:t=only(t,"limited=grid[k][0]=='X109'","limited=False")
        return t
    with patch.object(inspect,'getsource',code):
        x=fn(c,'JLR96',s,scale=scale)
    x['decision']=np.asarray(gate.rec);x['conservative']=np.asarray(gate.upper)
    if s!='native':
        np.testing.assert_allclose(x['decision'][1:,19:22],x['conservative'][:-1,4:7],atol=1.e-9)
        assert np.all(abs(x['conservative'][:,4:])+1.e-9>=abs(x['goal'][:,4:]))
        assert np.all(x['book'][:,4]/size+1e-9>=x['prior'])
    return x

exact=('exact','exact','score')
P7=path7('parity')
def parity():
    from .z8_jyp06_replay import compare
    seal7(P7,'parity',{'JLC01':exact},dict(note='纯实现精简。去除未激活分支，以一位恢复状态替代连续计数。主压原路径全部字段必须对齐，功能计数保留20组32项。核对7种场景包括原生。'),[V7,C7,S7,D5,checkdir(parent)])
    boot();rows=[]
    for s in ['normal',*tests,'native']:
        if s=='native':nt.prepare_native()
        for c in cost:
            z=play7(c,exact,s);b=ledger(c,parent,s)
            compare(z,b)
            rows.append(dict(case=s,cost=c,periods=len(z['nav'])-1,fields=len(z),identical=sum(np.array_equal(z[k],b[k])for k in z),targetMax=float(np.max(abs(z['decision']-b['decision']))),navMax=float(np.max(abs(z['nav']-b['nav']))),limitMax=float(np.max(abs(z['limits']-b['limits'])))))
            store(P7/f'{s}-{c}-JLC01.npz',**z)
            print(rows[-1],flush=True)
    rowsave(P7,'parity.csv',rows);finish(P7,dict(orders=False,forward=0));print(verified(P7))
if __name__=='__main__':
    try:parity()
    except Exception as e:record_failure(P7,e);raise

