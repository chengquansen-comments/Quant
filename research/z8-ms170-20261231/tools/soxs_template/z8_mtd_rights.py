"""Separate strategy ownership from balances. Test fixed upstream budgets and executable orders."""
from .z8_mtd_proof import *
from types import SimpleNamespace
qa=home/'08-inventory'
def tests():
    scenarios=['empty','residual','pending','partial','reverse']
    checks=[]
    for typ in scenarios:
        q=rights.Leg('SOXS')
        for val,live in [(-.12,False),(-.08,True),(0.,False),(-.10,False),(.04,False),(.10,True)]:
            held={'empty':0.,'residual':-.01,'pending':0.,'partial':-.02,'reverse':.04}[typ]
            assert q.continues(val)==live
            assert math0.priority([q.intention],[val])[0]==live
            inc=max(0.,abs(val)-float(math0.base.cap.same(np.array([held]),np.array([val]))[0]))
            if typ=='pending':inc=max(0.,inc-.01)
            assert inc>=0
            if held*val<0:assert abs(inc-abs(val))<1.e-10
            checks.append(dict(scenario=typ,prior=q.intention,signal=val,held=held,continuous=int(live),campaign=q.advance(val).campaign,need=inc))
            q=q.advance(val)
    return checks
def stock(c,sc):
    k=lead();x=stresspath(c,k,sc)
    raw=x['rights'][:,7:14];prior=x['rights'][:,:7]
    np.testing.assert_array_equal(prior[1:],raw[:-1])
    approval=x['approval'];goal=x['goal']
    held=approval[:,31:38];pending=np.pad(approval[:,38:42],((0,0),(0,3)))
    wanted=approval[:,17:24];continuity=prior*raw>0
    assert np.array_equal(continuity&(raw*wanted>0),x['rights'][:,14:21].astype(bool))
    assert (goal*raw>=-1.e-10).all()
    assert np.max(abs(goal)-abs(raw))<=1.e-8
    assert (pending>=-1.e-10).all()
    columns=[prior,raw,(raw!=0).astype(float),continuity.astype(float),wanted,goal,held,pending,x['core']]
    # Causal third selection; per-day counterfactual stock with fixed previous eligibility and same authorization.
    power=z.engine9.Layer(c,k,'BNO','fund')
    model=cfg(k);s=Combined([model]*1300);s.start(power)
    altered=0;trials=0;root=-1
    for i in range(1300):
        index=i+power.off
        dt=power.px[index,:4]/power.px[index-np.array([84,105,126]),:4]-1.
        choices=[int(row.argmax()) if max(row)>0 else -1 for row in dt]
        j=max(choices,key=choices.count)
        if choices.count(j)==1:j=choices[1]
        eligible=np.sum(dt>0,axis=0)>=2
        assert int(x['ticket'][i,1])==j
        cap=x['room'][i,1];refund=x['ticket'][i,3]
        target=z.fresh_ticket(root,j,eligible,min(cap,.50),refund,'ticket')
        assert target==int(x['ticket'][i,0])
        s.choice=(j,eligible)
        amounts=[]
        for h0 in [np.zeros(4),np.eye(4)[max(0,target)]*.001,np.eye(4)[(target+1)%4]*.12,np.ones(4)*.04]:
            s.owner=root;s.track.append({})
            obj=SimpleNamespace(info={'refund':refund})
            v=s.decide(i,None,h0,obj,cap)
            assert s.owner==target and np.count_nonzero(v)<=1 and (target>=0 or sum(v)==0.)
            assert sum(v)<=cap+1.e-9
            if target>=0:assert max(0.,sum(v)-h0[target])<=max(0.,cap-sum(h0))+1.e-9
            amounts.append(float(sum(v)));trials+=1
        altered+=int(max(amounts)-min(amounts)>1.e-9)
        root=target
    existing=np.logical_and(abs(held)>1.e-10,abs(raw)>1.e-10)
    # Counterfactual masks vary the inventory, never the direction or campaign.
    for alt in [np.zeros_like(held),held*.01,held,-held]:
        for i in range(len(goal)):
            assert np.array_equal(rights.priority_mask(prior[i],raw[i],alt[i],wanted[i],'both'),x['rights'][i,14:21].astype(bool))
    reentry=(raw!=0)&(prior==0);reentry[0]=False
    path=x['room']
    assert np.min(path[:,4]-x['prior'])>-1.e-8
    assert np.min(x['decision'][:,22]-np.maximum(x['prior'],x['third']))>-1.e-8
    z.store(qa/f'{c}-{sc}.npz',**dict(zip(['previous','strategy','eligible','continuous','preApproval','approved','held','pendingNew','atEnd'],columns)),third=x['ticket'],funding=path)
    firstNormal=stresspath(c,k,'normal')
    return dict(key=k,cost=c,case=sc,thirdTrials=trials,thirdChanges=altered,coreTrials=4*len(raw)*7,stockChanges=int(sum(np.any(abs(held-firstNormal['approval'][:,31:38])>1.e-9,1))),preChanges=sum(np.any(abs(raw-firstNormal['rights'][:,7:14])>1.e-9,1)),
                approvedChanges=sum(np.any(abs(goal-firstNormal['goal'])>1.e-9,1)),ownerFeedback=sum(x['ticket'][:,0]!=firstNormal['ticket'][:,0]),fresh=int(sum(reentry.flatten())),reentryStock=int(np.sum(reentry&existing)),exitStock=int(np.sum((raw==0)&(abs(held)>1.e-10))),
                earlyQuote=int(np.sum(continuity&(abs(held)<1.e-10))))
def run():
    if check(qa):return
    assert check(d5)
    seal(qa,'125-eligibility',[plan,d5,d4],dict(scope='固定同一决策、价格、前态、可用上限和回收。分别代入空仓、残仓、待成交、异向压力及部分成交。另比对整条账本中的资本反馈，原模式不改。代理段遵循原版。',assets=['BTC','ETH','SOL','HYPE','SOXS','SOXL','SPY'],third=['LLY','GLD','SLV','BNO']),{lead():cfg(lead())})
    try:
        save(qa,'synthetic',tests())
        save(qa,'inventory',[stock(c,sc) for c in costs for sc in ['normal','single','half','half3','stuck']])
        finish(qa,selected=lead())
    except Exception as exc:failed(qa,exc);raise
if __name__=='__main__':run()
