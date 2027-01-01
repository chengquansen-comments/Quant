"""JLC59. A shared solver for both monotone pressure checks. No shared credit."""
from .z8_jlv_source import *
from . import z8_jlc_repair as correction
from .z8_jyp06_replay import compare
P8=path8('parity')
def upper_allowed(need,ceiling,limit,n,allow_floor):
    full=need(ceiling)
    if full<=limit:return ceiling,False,full
    left=need(0.)
    if allow_floor:
        if full<=left+1e-9:return ceiling,False,full
        limit=max(limit,left+1e-10)
    if left>=limit:return 0.,True,full
    lo,hi=0.,ceiling
    for _ in range(n):
        mid=(lo+hi)/2
        if need(mid)>limit:hi=mid
        else:lo=mid
    return lo,True,full

class Shared(base7.Approval):
    def __init__(self,*args):
        super().__init__(*args)
        self.cache={};self.calls=0;self.hits=0
    def start(self,*args):
        self.cache.clear()
        return super().start(*args)
    def risk(self,mass,owed):
        self.calls+=1
        key=(float(owed),*mass)
        if key not in self.cache:self.cache[key]=guard.stress(mass,owed)
        else:self.hits+=1
        return self.cache[key]
    def limit(self,i,f0,held,add,eq):
        v,third=self.old[i]
        def pressure(z):
            w=guard.cleared(held,add,z,eq);w[4:]=v
            return self.risk(w,third)
        if f0>0 and np.any(abs(add[:4])>1.e-10):
            f,_,before=upper_allowed(pressure,f0,.8,16,False)
        else:f=f0;before=pressure(f0)
        assert 0<=f<=f0
        self.limits.append([i,f0,f,before,pressure(f),(f0-f)*sum(abs(add[:4]))*eq])
        return f

def bind_gate():
    import textwrap
    body=textwrap.dedent(inspect.getsource(base7.Approval.apply))
    a=body.index('    before=pressure(1.)');b=body.index('    desire=1.-ratio',a)
    body=body[:a]+"""    ratio,emergency,before=upper_allowed(pressure,1.,.95,18,True)
    cap=1. if emergency else 1.-floor
"""+body[b:]
    body=only(body,'guard.stress(np.r_[crypto,envelope(q)],self.owed)','self.risk(np.r_[crypto,envelope(q)],self.owed)')if 'envelope(q)'in body else only(body,'guard.stress(np.r_[crypto,mass],self.owed)','self.risk(np.r_[crypto,mass],self.owed)')
    body=only(body,'guard.stress(np.r_[crypto,upper],self.owed)','self.risk(np.r_[crypto,upper],self.owed)')
    ns=dict(globals());exec(compile(body,'<shared admission>','exec'),ns)
    return type('ReducedGate',(Shared,),dict(apply=ns['apply']))
Gate=bind_gate()

@lru_cache(None)
def weights8(c,k):return np.load(cy/f'{c}-{k}.npz')['w']
@lru_cache(None)
def industry8(c,k):
    if k in ['exact','unified']:return base7.industry7(c,k)
    return d.locally(industry.__wrapped__,V=sm)(c,k)
def allocate(c,a,s='normal',scale=None,off=(),coin_override=None,leg_override=None,telemetry=None):
    cr,se,vote=a
    hook=inspect.getsource
    def getter(fn):
        src=hook(fn)
        if fn is adapter.prep34.__globals__['build']and s=='exOil':
            src=src[:src.index('    if without:')]+src[src.index('    if h:'):]
        if fn.__name__=='budget_bind' and "if p['vote']:" in src and vote!='original':
            # r is the original 63/126/252 vector observed at the applicable cutoff.
            bits='((r>.5)+.5*(r==.5))'
            expr={'short':bits+'[0]','mid':bits+'[1]','long':bits+'[2]',
                  'slow':'np.mean('+bits+'[1:])','ends':'np.mean('+bits+'[::2])',
                  'fast':'np.mean('+bits+'[:2])','direct':'w','mean':'float(np.mean(r))',
                  'soft':'float(r[1])','majority':'float(np.median('+bits+'))'}[vote]
            src=only(src,"if p['vote']:",f"if not any(l<=i<h for l,h in {off!r}):frac={expr}\n                elif p['vote']:")
        return src
    gate=Gate('JLR96',s=='single',s=='native',())
    runner=d.locally(base7.play7,coin=weights8 if coin_override is None else lambda *args:coin_override,
                     industry7=industry8,Approval=lambda *args:gate)
    with patch.object(inspect,'getsource',getter):
        x=runner(c,(cr,se,'face'),s,scale,omit=off,custom=leg_override)
    if s=='exOil':assert 'BNO' not in x['assets']
    if telemetry is not None:telemetry.update(calls=gate.calls,skipped=gate.hits,evaluated=gate.calls-gate.hits)
    return x
base8=('same','unified50','original')
def parity():
    lock8(P8,'pressure',{'JLC59':base8},dict(logic='V7和加密使用同一个单调压力审批函数，保留95%与80%、18与16次二分各自的边界和恢复。相同持仓与义务在同一决策内共享已算压力，不跨期。所有旧仓净额和最终审批不变。加密采用统一的等价状态机。与JLC38按7场景和双成本逐字段核对。'),[support,sm,cy,D7,last7.tcase(mother)])
    boot();rows=[]
    for s in ['normal',*tests,'native']:
        if s=='native':nt.prepare_native()
        for c in cost:
            row=dict(case=s,cost=c)
            x=allocate(c,base8,s,telemetry=row);y=last7.look(c,mother,s)
            compare(x,y)
            row.update(arrays=len(x),identical=sum(np.array_equal(x[k],y[k])for k in x),navMax=max(abs(x['nav']-y['nav'])))
            print(row,flush=True)
            rows.append(row);store(P8/f'{s}-{c}-JLC59.npz',**x)
    rowsave(P8,'parity.csv',rows);finish(P8,dict(orders=False,forward=0));print(verified(P8))
if __name__=='__main__':
    try:parity()
    except Exception as e:record_failure(P8,e);raise

