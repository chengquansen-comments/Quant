"""Verify the original capital/obligation distinction in delayed execution; identical strategy code."""
from .z8_mui_book import *
def sim(c,k,scale=1.075,sc='normal',minute=True,route=None,strength=1.):
    if route is None and k in anchors:return priorC.sim(c,k,scale,sc,minute)
    seq=tuple(route)if route is not None else (k,)*(N+1)
    assert len(seq)==N+1
    clock=tuple(B if v==B else G for v in seq)
    f=inputsD(c)
    lag=int(sc=='single');n=N-cut;alloc=engine.a.F.Allocation
    original=alloc.permission;snap0=alloc.snapshot
    tape=np.zeros((n,8,7));before=np.zeros((n,7));outcome=before.copy();series=np.zeros((n,3,26))
    def observe(self,i,total,snap):
        tape[i]=snap
        if i==0:
            self.discount=np.zeros(3);self.lock=np.zeros(3)
        return snap0(self,i,total,snap)
    def permit(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net):
        regular,beta,info=original(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net)
        i=memory[0];t=max(0,i-lag);key=seq[cut+t]
        snap=tape[i,:,1:4]
        qty=snap[0];px=snap[1]/S;amt=qty*px;profit=snap[4]/S;high=snap[5]/S
        np.testing.assert_allclose(amt,held[1:4],rtol=0.,atol=1.e-9)
        before[i]=regular
        if i:
            prev=tape[i-1,:,1:4]
            need,sold=protect.receipts(prev[0],prev[1]/S,outcome[i-1,1:4],qty)
            rise=(px>prev[1]/S)&(prev[0]>1.e-10)
        else:need=sold=np.zeros(3);rise=np.zeros(3,bool)
        series[i,:,:2]=np.stack((need,sold),1)
        window=series[max(0,t-(0 if key=='244L'else 4)):t+1,:,:2].sum(0)
        look=tape[t,:,1:4]
        scores=protect.strength(key,look[0]*look[1]/S,look[5]/S,look[4]/S,f['sigma'][t],f['eff'][t],*window.T)
        repair=(f['eff'][t,:,0]>0.)&rise
        if lag:repair&=(t>0)&(look[1]>tape[max(0,t-1),1,1:4])
        ref=f['base'][cut+t,1:]*scale
        signal=scores[:,-1]
        upper=regular[1:4]
        if key not in variants or strength==0. or (lag and i==0):
            signal=np.zeros(3);self.discount[:]=0.;self.lock[:]=0.
        final,self.discount,self.lock,detail=protect.protect(ref,upper,amt,px,self.discount,self.lock,signal,repair,strength)
        if key in variants:
            regular=regular.copy();regular[1:4]=final
            self.water.prev=(*self.water.prev[:2],regular.copy())
        outcome[i]=regular
        series[i,:,2:]=np.column_stack([window,amt,profit,high,ref,upper,scores,repair,self.lock*px,detail,np.maximum(0.,np.minimum(amt,upper)-regular[1:4])])
        return regular,beta,info
    with patch.object(alloc,'snapshot',observe),patch.object(alloc,'permission',permit):
        x,m=priorC.priorC.sim(c,G,scale,sc,minute,route=clock)
    np.testing.assert_allclose(outcome[:,:4],x['goal'][:,:4],atol=1.e-8,rtol=1.e-10)
    np.testing.assert_allclose(before[:,0],outcome[:,0],atol=1.e-10)
    # Reserve is cash, not the delayed leveraged notional. Old inventory must always remain reserved.
    assert np.min(x['book'][:,4]/S-x['prior'])>=-1.e-8
    assert np.min(x['decision'][:,22]-np.maximum(x['prior'],x['third']))>=-1.e-8
    if sc!='single':assert np.min(x['book'][:,4]/S-np.maximum(x['prior'],x['third']))>=-1.e-8
    x['stockTest']=series;x['preProtect']=before;x['inventoryTest']=tape
    return x,m
