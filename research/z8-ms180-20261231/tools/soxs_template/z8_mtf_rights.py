"""Separate strategy ownership from balances. Test fixed upstream budgets and executable orders."""
from .z8_mtf_proof import *
from types import SimpleNamespace
qa=home/'07-inventory'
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
def collision_test():
    # Keep the same instrument and daily strategy intention with no fill, a partial
    # re-entry, a pending purchase or a synthetic signed reversal. Each approval is bounded.
    out=[]
    rule=cfg(lead());gate=a.settings()['109b']
    base=ce.make_permit()
    stress=a.guard.stress
    request=np.array([0.,.38,.25,.18,-.45,.38,.0])
    prev=np.array([0.,.22,.0,.18,-.34,.34,0.])
    mask=math0.priority(prev,request)
    for name,old,working in [('empty',[0.]*7,[0.]*7),('residual',[0.,.05,.01,.28,-.4,.26,0.],[0.]*7),
        ('overlap',[.12,.5,.18,.4,-.30,.28,0.],[.02,.08,0.,0.,0.,0.,0.]),
        ('reverse',[0.,.4,0.,.4,.20,.1,0.],[0.]*7),
        ('pending',[0.,.42,.2,.22,-.4,.1,0.],[0.,.08,.04,0.,0.,0.,0.])]:
        h=np.array(old);pending=np.array(working);carry=h.copy()
        net=request[4:].copy()
        allowed,ratio,info=policy.approve(rule,base,gate,h,pending,carry,request,.10,[1.10,1.05],prev,request,stress,net)
        cut=policy.exit_load(h,carry,request)
        np.testing.assert_array_equal(mask,math0.priority(prev,request))
        assert np.max(abs(allowed)-abs(request))<=1.e-9
        for idx in range(7):
            a0=rights.Leg(str(idx),prev[idx])
            assert a0.continues(request[idx])==mask[idx]
            out.append(dict(case=name,index=idx,held=h[idx],pending=pending[idx],intent=request[idx],priority=mask[idx],exit=cut[idx],allowed=allowed[idx],line=info[3],pressure=info[2]))
    return out

def check_receipt():
    rec=[]
    for j in range(7):
        sign=-1 if j==4 else 1
        q=np.zeros(7);q[j]=sign
        px=np.ones(7)*.1
        for name,reduction,requested,veto,mark in [('price',0,.5,False,.55),('unfilled',0,.5,False,1.),('partial',.25,.5,False,1.),('beyond',.75,.5,False,1.),('no_sale_plan',.5,0.,False,1.),('subscription',.5,.5,True,1.),('residual',.9,1.,False,1.2),('reverse',1.2,1.5,False,.9)]:
            proof=np.full(3,0. if veto else -sign)
            seen=control.receipt((q,px,q*px*(1-requested)),(q*(1-reduction),px*mark),proof)
            amount=0. if veto and j>=4 else min(1.,requested,reduction)*.1
            assert abs(seen.sum()-amount)<1.e-10 and abs(seen[j]-amount)<1.e-10
            rec.append(dict(leg=j,case=name,reduction=reduction,priorIntent=requested,mark=mark,expected=amount,observed=seen[j]))
    return rec

def run():
    if check(qa):return
    assert check(d5)
    seal(qa,'135-eligibility',[plan,d5,d4],dict(scope='固定同一决策、价格、前态、可用上限和回收。分别代入空仓、残仓、待成交、异向压力及部分成交。另比对整条账本中的资本反馈，原模式不改。代理段遵循原版。',assets=['BTC','ETH','SOL','HYPE','SOXS','SOXL','SPY'],third=['LLY','GLD','SLV','BNO']),{lead():cfg(lead())})
    try:
        save(qa,'proof_test',check_receipt());save(qa,'synthetic',tests());save(qa,'collision',collision_test())
        save(qa,'inventory',[stock(c,sc) for c in costs for sc in ['normal','single','half','half3','stuck']])
        finish(qa,selected=lead())
    except Exception as exc:failed(qa,exc);raise
if __name__=='__main__':run()
