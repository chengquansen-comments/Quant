"""R10 early daily proxy. Public data only. Signed SOXS and reserved legacy positions."""
from .z8_r10_panel import *
from . import z8_jlc60r_review as review,z8_jlr96_review as parent,z8_jx140_budget as guard
from . import z8_jx43_guard as credit,z8_jlc60r_official as reg,z8_jlr96_official as old
from .z8_jlv_ledger import upper_allowed
from . import z1_audit_engine as z1
from functools import lru_cache
from types import SimpleNamespace
import warnings
SCALE=75000
FEE={'main':.001,'stress':.003}
variants={'R':'R 单腿原额度','B':'JLR96 单腿原额度','Rfull':'R 将双腿信号名义集中给 ETH，最多两倍原腿',
          'Rcash':'R 早期加密无持仓','Rhold':'R 早期 ETH 一倍跟随','Rlow':'R 原腿九成','Rhigh':'R 原腿一成上浮',
          'Rlag':'R 早期加密延后一共同日','Rhalf':'R 早期加密减仓半量','RdelayV':'R 早期半导体延迟',
          'Rwait':'R 双核满252期才交易','Rswap':'R 早期换仓遇阻，旧仓先占用'}
def uid(k):return 'Z8.R10-'+k+'@'+('0.1.1' if k in ('B','Rswap') else '0.1.0')
def bank(k,c):
    model='exact'if k=='B'else 'cool'
    p=SimpleNamespace(**dict(np.load(OUT/'market.npz')))
    a=dict(np.load(V/f'{c}-{model}.npz'))
    n=len(p.ds);start=int(p.start)
    assert np.array_equal(p.ds[start:],a['dates'][:n-start])
    v=np.zeros((n,3));v[start:]=a['exp'][:n-start]
    values=np.ones(n);values[start:]=a['x'][:n-start,0]
    rv=values[1:]/values[:-1]-1
    # At inception no semi P&L is credited for the period preceding the first close.
    rv[start-1]=0.
    turn=np.zeros(n);turn[start:]=a['flow'][:n-start,0]+np.r_[0,a['turn'][:n-start-1]]
    if k=='RdelayV':
        b=dict(np.load(HOME/'z8-r10-delay_20261229'/f'{c}-cool-late.npz'))
        v[start:]=b['exp'][:n-start];rv[start:]=np.diff(b['x'][:n-start,0])/b['x'][:n-start-1,0]
        turn[start:]=b['flow'][:n-start,0]+np.r_[0,b['turn'][:n-start-1]]
    jj=np.searchsorted(p.times,p.ds)
    assert np.array_equal(p.ds,p.times[jj])
    data=getattr(p,c)[jj].copy()
    pre=p.ds<'2021'
    if k=='Rcash':data[pre,1]=0.
    if k=='Rhold':data[pre,1]=1.
    if k in ('Rlow','Rhigh','Rfull'):data[pre,1]*={'Rlow':.90,'Rhigh':1.10,'Rfull':2.}[k]
    if k=='Rlag':data=np.vstack([np.zeros(4),data[:-1]])
    assert not np.any(data[pre][:,[0,2,3]]) and not np.any(data[:,3])
    close=np.column_stack((p.quotes[:,:3],np.ones(len(p.times))))
    opening=np.column_stack((p.quotes[:,3:],np.ones(len(p.times))))
    assert np.isfinite(close).all()and (opening>0).all()
    prev=np.zeros(4);cr=[]
    for i,(l,h)in enumerate(zip(jj,jj[1:])):
        fx=opening[l]/close[l]
        new=data[i]
        earn=prev@(fx-1)+new@(close[h]/close[l]-fx)-FEE[c]*(abs(new-prev)@fx)
        cr.append(earn)
        prev=new*(close[h]/close[l])
    cr=np.asarray(cr);assert min(cr)>-1
    # Volatility is measured on common closes, including intervening weekend P&L exactly once.
    r=np.column_stack((cr,rv));ix=np.vstack([np.ones(2),np.cumprod(1+r,0)])
    vol={h:np.maximum(1e-6,np.lib.stride_tricks.sliding_window_view(r,h,axis=0).std(2,ddof=1))for h in [63,126,252]}
    ready=start+252
    target=np.full(n,.5);vote=np.zeros(n)
    for i in range(ready,n):
        ratios=[vol[h][i-h,1]/sum(vol[h][i-h])for h in ([63,126,252]if k=='B'else[63,252])]
        target[i]=np.clip(ratios[-1],.35,.65)
        vote[i]=np.mean([float(z>.5)+.5*float(z==.5) for z in ratios])
    # Unseasoned core shares stay fixed. The first full inverse vol observation is used from the next close.
    capital=z1.outer(p.ds.tolist(),ix,np.column_stack([data.sum(1),abs(v).sum(1)]),
        z1.Rule(.55,.25,'2month',252,.35,1.),start=ready+1,vol=target,fee_rate=FEE[c],detail=True)
    share=np.full(n,.5);share[ready+1:]=capital['leg'][:,0]/capital['nav']
    return SimpleNamespace(**vars(p),v=v,rv=rv,turn=turn,jj=jj,close=close,opening=opening,w=data,share=share,vote=vote,ready=ready)

def risk(x,old,pending,owed):
    def f(t):return guard.stress(np.r_[old+t*x,pending],owed)
    return upper_allowed(f,1.,.8,16,False)[0] if sum(x)>1.e-10 else 1.

def simulate(k,c):
    p=bank(k,c);base=k=='B'
    state=dict(age_cut=[0.,0.],deferred=0.,up=0,next_v7=[0.]*3)
    held=np.zeros(11);age=np.zeros(7);prior=np.zeros(4)
    cap=last=0.;bonus=np.zeros(2);reserve0=0.;winner=-1
    rows=[];calendar=[1.];db=[];fee=FEE[c];prev_scale=0.
    for i,(l,h)in enumerate(zip(p.jj,p.jj[1:])):
        t=p.ds[i];sc=p.share[i];warm=i>p.ready
        w=p.w[i]*sc*1.075;v=p.v[i]*(1-sc)*1.075
        if k=='Rwait'and not warm:w=w*0;v=v*0
        core=np.r_[w,v];old3=held[7:]
        # Original room envelope with the unavailable upstream shadow replaced by a 50% absolute ceiling.
        spare=credit.live_room(held[:7],max(1.e-9,1-reserve0),core,.5)
        cap=min(.5,spare,cap+(.025 if cap<=1e-10 else .05))
        if i==0 or t[:7]!=p.ds[i-1][:7]:
            best=int(np.argmax(p.score[i]));winner=best if p.score[i,best]>0 else -1
            strength=np.tanh(p.score[i,winner]) if winner>=0 else 0.
        reserve=max(sum(old3),cap)
        third=np.zeros(4)
        if winner>=0:
            want=min(.5,cap*1.5*strength) if base else cap
            want=min(want,old3[winner]+(.025 if last<=1e-10 else .05))
            charge=guard.stress(guard.stack(held[:7],core*(1-sum(old3))),sum(old3))
            third[winner]=min(want,old3[winner]+max(0.,(.8-charge)/(.45+1.05*.15*.55+.01)))
        last=third.sum()
        free=warm and reserve<=1.e-10 and reserve0<=1.e-10
        aim=.15*np.array([p.vote[i],1-p.vote[i]]) if free else np.zeros(2)
        bonus=np.minimum(aim,bonus+.05)
        if not free:bonus[:]=0.
        core*=1-reserve;core[:4]*=1+bonus[0];core[4:]*=1+bonus[1]
        carry=np.r_[prior,state['next_v7']]
        frame=dict(day=str(t),held=held.tolist(),inventory_age=age.tolist(),prior_core=carry.tolist(),
                   pending=[0.]*11,pre_age_core=core.tolist(),third=third.tolist(),reserve=float(reserve),
                   third_limit=min(.5,1.5*cap if base else cap))
        approved=(parent if base else review).close(frame,state,SCALE)
        state=approved['state'];goal=np.array(approved['core'])
        qv=abs(goal[4:]).sum()/max(1.e-12,abs(p.v[i]).sum())
        if not abs(p.v[i]).sum() and i>=int(p.start) and not(k=='Rwait'and not warm):
            qv=(1-sc)*1.075*(1-reserve)*(1+bonus[1])
        # Reductions may be delayed. Additional orders must survive overlap with the old quantities.
        inc=np.maximum(0.,goal[:4]-held[:4]);owed=np.maximum(third,old3).sum()
        riskv=np.maximum(guard.stack(carry[4:],goal[4:]),guard.stack(held[4:7],goal[4:]))
        adj=risk(inc,held[:4],riskv,owed)
        sold=np.maximum(0.,held[:4]-goal[:4])
        qty=held[:4]-sold*(.5 if k=='Rhalf'or(k=='Rswap'and inc.sum()>0)else 1.)+inc*adj
        assert t>='2021'or not np.any(qty[[0,2,3]])
        if t<'2021':assert not np.any(held[[0,2,3]])
        fx=p.opening[l]/p.close[l];cash_fee=abs(qty-held[:4])@fx*fee
        intraday=held[:4]@(fx-1)-cash_fee
        ratio=p.close[l+1:h+1]/p.close[l]
        cc=intraday+(ratio-fx)@qty
        cr=float(cc[-1]);coin=qty*ratio[-1]
        # The V7 replay already pays internal fees. Charge only changes of the outer subscription.
        vturn=abs(qv-prev_scale)*abs(p.v[i]).sum()
        vr=qv*p.rv[i]-fee*vturn
        nextv=p.v[i+1]*qv*(1+p.rv[i])
        if i<int(p.start):assert abs(vr)<1.e-14
        op=p.op[i+1]/p.cl[i];end=p.cl[i+1]/p.cl[i]
        kept=np.minimum(old3,third);add=third-kept
        done=(old3-kept)*(.5 if k=='Rswap' and sum(add)>1.e-10 else 1.)
        new=old3-done
        scale=min(1.,max(0.,sum(third)-new@op-fee*(done@op))/max(1.e-15,(1+fee)*(add@op)))
        if k=='Rswap':scale=min(scale,max(0.,reserve-sum(new))/max(sum(add),1.e-15))
        added=add*scale;new+=added
        tt=(done+added)@op
        tr=old3@(op-1)+new@(end-op)-fee*tt
        gross=abs(qty).sum()+abs(goal[4:]).sum()+new.sum()
        blend=cr+vr+tr
        if min(cc)<-1 or blend<=-1:raise ArithmeticError((k,c,t,'insolvent',min(cc),blend))
        q0=calendar[-1]
        calendar.extend((q0*(1+cc[:-1])).tolist());calendar.append(q0*(1+blend))
        actual=guard.stress(np.r_[qty,riskv],owed)
        row=[cr,vr,tr,gross,qty.sum(),abs(goal[4:]).sum(),new.sum(),reserve,sc,actual,
             cash_fee/fee+vturn+p.turn[i+1]*qv+tt,cash_fee+fee*(vturn+tt),adj,*qty]
        rows.append(row)
        db.append([*held,*core,*goal,*third,*age])
        post=np.r_[coin,nextv,new*end]
        overlap=np.where(held[:7]*post[:7]>0,np.minimum(abs(held[:7]),np.r_[abs(qty),abs(goal[4:])]),0.)
        # End-of-interval holdings age by one decision, including newly opened inventory.
        age=np.where(abs(post[:7])>1.e-12,1+age*overlap/np.maximum(np.r_[abs(qty),abs(goal[4:])],1.e-10),0.)
        age=np.minimum(age,i+1.)
        prior=goal[:4];reserve0=reserve;held=post;prev_scale=qv
    early=np.array(rows);trace=np.array(db)
    assert np.all(np.isfinite(early)) and np.all(early[p.ds[:-1]<'2021',:][:,[13,15,16]]==0.)
    assert np.all(early[:,7]*(1.5 if base else 1.)>=early[:,6]-1.e-9)
    assert np.all(early[:,7]>=trace[:,7:11].sum(1)-1.e-9)
    # At handover charge the change to official initialized crypto inventory, close the old third,
    # and align V7 economic exposure to the historic starting reference.
    archive=old if base else reg
    init=read(archive.BUNDLE/f'{c}-inputs.json')['frames'][0]
    seed=np.r_[init['held'][:4],init['prior_core'][4:],np.zeros(4)]
    diff=abs(held-seed)
    costs=fee*np.array([sum(diff[:4]),sum(diff[4:7]),sum(diff[7:])])
    early[-1,:3]-=costs;early[-1,10]+=sum(diff);early[-1,11]+=sum(costs)
    calendar[-1]-=calendar[p.jj[-2]]*sum(costs)
    nav=np.r_[1.,(1+early[:,:3].sum(1)).cumprod()]
    np.testing.assert_allclose(nav,np.array(calendar)[p.jj],rtol=1.e-10)
    return dict(rows=early,nav=nav,cal=np.array(calendar),trace=trace,dates=p.ds,opening=seed,
                previous=held,bridge=costs,ready=p.ds[p.ready+1])
