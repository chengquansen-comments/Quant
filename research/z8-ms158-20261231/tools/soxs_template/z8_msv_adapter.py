"""Read-only V7 partial subscriptions, point-in-time book and split settlement."""
from .z8_msv_ledger_r1 import *
from .z8_msv_policy import GateRule,permission
C=H/'00-parity'
@lru_cache(4)
def components(c,panel):
    raw=eng.load(B/f'{c}.npz')[panel]
    flow=eng.load(B/f'{c}-{panel}-map.npz')
    # Financing and transfers which cannot be assigned to a single internal trade are explicit.
    out=np.zeros((len(raw),4));t=np.arange(len(raw))
    out[:,0]=raw[:,[0,1,4,5]].sum(1)
    out[t,flow['route']]+=raw[:,2]+raw[:,6]
    out[:,3]+=raw[:,3]+raw[:,7]+raw[:,8]
    np.testing.assert_allclose(raw.sum(1),out.sum(1),atol=1.e-10)
    return out
def impact(factors,basegoal,parts):
    size=abs(basegoal)
    common=size@(factors-1)/sum(size)if sum(size)>1.e-12 else 0.
    return (factors-1)@parts[:3]+common*parts[3]
def late(c,rule,s='normal',scale=None,schedule=None):
    n=94 if s=='native'else 1300
    rules=schedule if schedule is not None else [rule]*n
    assert n==len(rules)
    changes=[Rule()]*(1300-n)+[run0.spec['29'] if p.release else Rule() for p in rules]
    records=[];payment=[];charges=[]
    parts=components(c,'late')
    leverage=scale if scale is not None else 1.075
    class Sub(rt.motor.Gate):
        def __init__(self,*args):
            super().__init__(*args)
            self.memory=[0,0];self.debit=np.zeros(3)
            self.stats=[];self.paid=[];self.fees=[]
            records.append(self.stats);payment.append(self.paid);charges.append(self.fees)
        def apply(self,i,raw,share,r,common,fv):
            f=super().apply(i,raw,share,r,common,fv)
            target=common*share
            new,beta,values=permission(rules[i],self.pos,self.pending,self.carry5,target,self.owed,[r['cratio'],r['vratio']],self.memory,guard.stress)
            if not np.array_equal(new[4:],target[4:]):
                self.net=self.net-(target[4:]-new[4:])
                self.upper[-1][4:7]=self.net
                common[4:]=new[4:]/share
            if not np.array_equal(new[:4],target[:4]):common[:4]=new[:4]/share
            self.beta=beta;self.original=target[4:].copy()
            self.stats.append(np.r_[values,beta,target,new,self.pos,self.pending[:4],self.carry5[4:]])
            if not self.native:r['leg_settle']=self.settle
            return f
        def debit_turn(self,i,cur,prev,before):
            debit=1.-(1.-cur)*self.beta
            units=abs(before[4:])
            fees=abs(debit-self.debit)*units
            out=abs(cur-prev)*sum(units) if np.all(self.beta==1.)and np.all(self.debit==prev)else fees.sum()
            if np.all(self.beta==1.):debit[:]=cur
            self.debit=debit;self.fees.append(fees)
            return out
        def settle(self,i,initial,mult,credit):
            # Called at the original settlement, never during the allocation.
            assert len(self.paid)==i
            delta=impact(self.beta,self.original,parts[i])*leverage*initial*mult
            value=credit+delta
            assert abs(value-(parts[i].sum()*leverage*initial*mult+delta))<1.e-6
            self.paid.append([credit,delta,value])
            return value
    adapted=NS(assets=rt.assets,proposal=rt.proposal,motor=NS(Gate=Sub,allocate=rt.motor.allocate),isolated=rt.isolated)
    runner=m.d.locally(base.engine,rt=adapted)
    orig=inspect.getsource
    def hook(fn):
        text=orig(fn)
        if fn.__name__=='ages':
            token='0. if native else abs(cur-debit)*abs(before[4:]).sum()'
            assert text.count(token)==1
            text=text.replace(token,'0. if native else gate.debit_turn(i,cur,debit,before)')
        if fn.__name__=='replay':
            token="        credit=float(semi[i]*initial)*row['vratio'] if hybrid else 0."
            if token in text:text=text.replace(token,token+"\n        if hybrid:credit=row['leg_settle'](i,initial,row['vratio'],credit)")
        return text
    eng.boot()
    if s=='native':eng.native()
    with patch.object(inspect,'getsource',hook):
        x,_,_=m.d.locally(base.late,engine=runner)(c,Rule(),case=s,scale=scale,changes=changes)
    trace=np.stack(records[-1])
    assert len(trace)==n
    out=dict(approval=trace)
    if s!='native':
        fees=np.stack(charges[-1])*S*proxy.FEE[c]
        money=np.stack(payment[-1])
        np.testing.assert_allclose(trace[:,24:31],x['goal'],atol=1.e-10)
        np.testing.assert_allclose(money[:,2],x['book'][:,2],atol=1.e-7)
        np.testing.assert_allclose(fees.sum(1),x['book'][:,16],atol=1.e-7)
        out.update(payout=money,fee=fees)
    return x,out
def early(c,rule,scale=None,schedule=None):
    rules=schedule if schedule is not None else [rule]*CUT
    parts=components(c,'early');memory=[0,0];trace=[];previous=np.ones(3)
    def intervene(i,goal,core,held,carry,third,old3,bonus,state,qv,prev_scale,v,fee,rv,turn,vr):
        nonlocal previous
        t=i-j.start
        assert t==len(trace)
        new,beta,vals=permission(rules[t],held[:7],np.zeros(7),carry,goal,np.maximum(third,old3).sum(),1.+bonus,memory,guard.stress)
        if not np.all(beta==1.):
            state['next_v7']=(np.array(state['next_v7'])-(goal[4:]-new[4:])).tolist()
        if not (np.all(beta==1.)and np.all(previous==1.)):
            turn=abs(qv*beta-prev_scale*previous)@abs(v)
            vr=qv*(rv+impact(beta,goal[4:],parts[t]))-fee*turn
        previous=beta.copy()
        assert abs(rv-parts[t].sum())<1.e-9
        trace.append(np.r_[vals,beta,goal,new,held[:7],np.zeros(4),carry[4:]])
        return new,beta,turn,vr
    src=inspect.getsource(run0.early)
    token='    env=dict(vars(proxy),alpha='
    insert="""    edit('        inc=np.maximum(0.,goal[:4]-held[:4])','''        vturn=abs(qv-prev_scale)*abs(p.v[i]).sum()
        vr=qv*p.rv[i]-fee*vturn
        beta0=np.ones(3)
        if i>=first:goal,beta0,vturn,vr=intervene(i,goal,core,held,carry,third,old3,bonus,state,qv,prev_scale,p.v[i],fee,p.rv[i],vturn,vr)
        inc=np.maximum(0.,goal[:4]-held[:4])''')
"""
    extra="""    edit('        vturn=abs(qv-prev_scale)*abs(p.v[i]).sum()','')
    edit('        vr=qv*p.rv[i]-fee*vturn','')
    edit('        nextv=p.v[i+1]*qv*(1+p.rv[i])','        nextv=p.v[i+1]*qv*(1+p.rv[i])*beta0')
"""
    assert src.count(token)==1
    src=src.replace(token,extra+insert+'    env=dict(vars(proxy),intervene=intervene,alpha=')
    ns=dict(vars(run0),intervene=intervene)
    exec(compile(src,'<MS53 proxy>','exec'),ns)
    v=ns['early'](c,Rule(),scale,[run0.spec['29']if t.release else Rule() for t in rules])
    return v,np.stack(trace)
def full(c,rule,scale=None,schedule=None):
    x,t=late(c,rule,scale=scale,schedule=None if schedule is None else schedule[CUT:])
    y,t['early']=early(c,rule,scale,None if schedule is None else schedule[:CUT])
    return eng.join(x,y),x,t
def run():
    valid(B)
    lock(C,'MS53-parity',[B,old.P,old.E2],dict(scope='仅复现MS02。关开关后逐数组核对。代理段、完整执行、逐工具调拨费和三本账内外部收益都必须相同。'))
    rows=[]
    for c in COST:
        v,x,t=full(c,GateRule())
        for part,other in [(v,old.view(c,'D')),(x,old.resolve('D',c,'normal'))]:
            for k in part:np.testing.assert_array_equal(part[k],other[k],err_msg=k)
        h.store(C/f'{c}.npz',**t)
        rows.append(dict(cost=c,n=len(t['approval']),error=0,fee=sum(t['fee'].sum(1)),paid=sum(t['payout'][:,2])))
        print(c,rows[-1],flush=True)
    tab(C/'off.csv',rows);done(C,identical=True)
if __name__=='__main__':
    try:run()
    except Exception as e:fail(C,e);raise
