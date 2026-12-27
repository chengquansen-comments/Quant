"""WX33. Separate drift, transfers, idle capital, signed target exposure and compounding."""
from . import z8_wx29_run as prior,z8_wx29_combined as previous
from .z8_wx29_run import w,d,orig,core,rb,blocks,ds,j,np,Path,time,lru_cache
from .z8_wx21_coverage_r2 import drawdowns
from itertools import permutations
R=w.R
folder=lambda s:R/('z8-'+s+'_20261227')
sleeves=R/'z8-wx18-sleeves-r2_20261226'
legs=R/'z8-wx22-daily_20261226'
logs=R/'z8-wx11-12_20261226'
A=folder('wx33-growth');B=folder('wx34-budget');C=folder('wx34-check');D=folder('wx34-review')
N=75000
def load(p):return dict(np.load(p))
def protocol():
    assert w.registration.configuration()['strategy']==j and not w.registration.configuration()['orders_enabled']
    return dict(strategy_id='Z8.WX33-growth',strategy_version='1.0.0',baseline=j,capital=N,costs=d.du.u.COST,controls=[j],
     variants={'Z8.WX33-'+str(n)+'@1.0.0':n for n in [5,21,63]},windows=[ds[0],ds[982],ds[-1]],
     data_visibility=dict(parent={p.name:w.verified(p)for p in [sleeves,logs,legs,prior.run29,previous.check29]},script=w.digest(Path(__file__))),
     parameters=dict(question='盈利是否与资本份额及仓内杠杆同步扩大？若未来风险同时伴随高收益，或主要来自市场状态，不据此全面降仓。21期为主，5、63反证。近21期净贡献正、份额增、仓内名义杠杆增同时成立，按两仓分别计。预查21期盈利与有效预算及杠杆上升的加密前后240/35个日期，V7为158/76个。原份额单列。',
        method='连续账户按每期净值倍数折算目标金额，拆为账户复合权益、上游两核心份额、扣第三仓预留后的可用比例、仓内名义杠杆的乘积。以24种次序平均分解每次变化。份额按前一期收益漂移与主动调拨拆分。另按固定执行规模核对目标、下一期末已持有名义与下一目标增量。V7以历史目标代理，方向按3倍SOXL减SOXS，SPY单列。'),
     execution='共同收盘t只用截至t已完成的损益、份额及t允许目标，未来从t与t+1两起点各看随后5及21期，标签不跨入篮，按日期分段。只读归因，不修改策略。',
     scoring='分别列阶段、非重叠及下探、上涨、期末、最差5%与占用。逐轮J01净值达到10%回撤峰值与最差单日另列。只作诊断。')
def attribution(f):
    # Exact symmetric first difference, valid even when exposure is zero.
    prev=f[:-1];now=f[1:];out=np.zeros_like(now)
    for order in permutations(range(4)):
        x=prev.copy()
        for k in order:
            old=x.prod(1);x[:,k]=now[:,k];out[:,k]+=x.prod(1)-old
    out/=24
    np.testing.assert_allclose(out.sum(1),np.diff(f.prod(1)),atol=1.e-9)
    return out
def run():
    A.mkdir(exist_ok=True);w.freeze(A,protocol());print('sealed')
    daily=[];stats=[];episodes=[];rows=[];trans=[]
    for c in w.cost:
        b=load(sleeves/(c+'.npz'));a=load(logs/'parts'/(c+'-J01-normal.npz'));v=load(legs/(c+'.npz'))
        assert list(b['dates'])==ds
        y=a['nav']/N;n=len(y)-1;idx=np.arange(n)
        np.testing.assert_allclose(y,prior.core.load(c,'J')['nav']/N)
        x=a['chosen']/N
        gross=np.c_[abs(x[:,:4]).sum(1),abs(x[:,4:]).sum(1)]
        cap=b['budget'][:,:2]/N;share=b['shares'][:-1];free=1-a['trace'][:,1]
        np.testing.assert_allclose(share*free[:,None],cap)
        lev=gross/cap
        np.testing.assert_allclose(v['lev'],lev[:,1])
        credit=np.vstack([np.zeros(3),np.cumsum(y[:-1,None]*a['legs']/N,0)])
        np.testing.assert_allclose(credit.sum(1),y-1,atol=1e-8)
        k0=b['shares']-b['drift'];assert (abs(k0[:,0])>1.e-9).sum()==5
        for t in np.flatnonzero(abs(k0[:,0])>1.e-9):trans.append(dict(cost=c,day=ds[t],before=b['drift'][t,0],after=b['shares'][t,0],change=k0[t,0]))
        w.store(A/(c+'.npz'),nav=y,dates=ds,share=share,free=free,lev=lev,credit=credit,gross=gross,actual=a['book'][:,6:8]/N,active=k0,sector=v['sector'])
        for j0,name in enumerate(['crypto','v7']):
            f=np.c_[y[:-1],share[:,j0],free,lev[:,j0]]
            sh=attribution(f)/y[:-2,None]
            aug=np.zeros((n,5))
            aug[1:,0]=sh[:,0];aug[1:,3:]=sh[:,2:]
            # A linear term in share, evaluated at symmetric other factors, even on flat-share days.
            left=f[:-1,[0,2,3]];right=f[1:,[0,2,3]]
            mul=np.zeros(n-1)
            for code in range(8):
                u=np.array([bool(code>>q&1)for q in range(3)])
                mul+=np.where(u,right,left).prod(1)/(4 if u.sum()in [0,3]else 12)
            aug[1:,1]=mul*(b['drift'][1:n,j0]-share[:-1,j0])/y[:-2]
            aug[1:,2]=mul*k0[1:n,j0]/y[:-2]
            np.testing.assert_allclose(aug.sum(1)[1:],np.diff(f.prod(1))/y[:-2],atol=1.e-10)
            p=credit[:,j0];s=share[:,j0];l=lev[:,j0];g=gross[:,j0]
            for i in range(n):
                daily.append(dict(cost=c,market=name,day=ds[i],share=s[i],free=free[i],budget=cap[i,j0],leverage=l[i],target=g[i],prior=a['book'][i-1,6+j0]/N if i else None,
                 wealth=aug[i,0],drift=aug[i,1],transfer=aug[i,2],available=aug[i,3],lever=aug[i,4]))
            for ph,start,end in w.spans:
                u=idx[(idx>=max(start,1))&(idx<end)]
                rows.append(dict(cost=c,market=name,phase=ph,share=s[u].mean(),budget=cap[u,j0].mean(),lev=l[u].mean(),target=g[u].mean(),
                 **dict(zip(['wealth','drift','transfer','available','lever'],aug[u].clip(min=0).sum(0)/aug[u].clip(min=0).sum()))))
            for L in [5,21,63]:
                up=(p[:-1]>np.roll(p[:-1],L));more=s>np.roll(s,L);rise=l>np.roll(l,L)
                for H in [5,21]:
                    for lag in [0,1]:
                        for ph,start,end in w.spans:
                            ok=(idx>=max(L,start))&(idx+H+lag<=end)&~((idx<982)&(idx+H+lag>982))
                            for state,mask in [('all',up|~up),('profit',up),('together',up&more&rise),('other',up&~(more&rise)),('onlyLever',up&rise&~more),('onlyShare',up&more&~rise),('neither',up&~more&~rise)]:
                                ts=idx[ok&mask]
                                for apart in [0,1]:
                                    t=ts if not apart else np.asarray(separate(ts,H),int)
                                    if not len(t):continue
                                    a0=t+lag;u=a0[:,None]+np.arange(H+1)
                                    z=(p[u]-p[a0,None])/y[a0,None];net=y[u]/y[a0,None]-1
                                    stats.append(dict(cost=c,market=name,L=L,H=H,lag=lag,phase=ph,state=state,apart=apart,n=len(t),meanTarget=g[t].mean(),days=(z[:,-1]<0).mean(),down=z.min(1).mean(),up=z.max(1).mean(),gain=z[:,-1].mean(),tail=orig.review.worst(z[:,-1]),bookDown=net.min(1).mean(),bookGain=net[:,-1].mean()))
            for ep in drawdowns(np.log(y),ds):
                if ep['depth']<.10:continue
                t=ep['peak'];q=ep['trough'];j0day=t+np.argmin(a['legs'][t:q,j0])
                for u,tag in [(t,'peak'),(j0day,'worst')]:
                    if u<21:continue
                    episodes.append(dict(cost=c,market=name,when=tag,day=ds[u],peak=ds[t],trough=ds[q],loss=(p[q]-p[t])/y[t],profit=(p[u]-p[u-21])/y[u],deltaShare=s[u]-s[u-21],deltaLev=l[u]-l[u-21],gross=g[u],joint=int(p[u]>p[u-21]and s[u]>s[u-21]and l[u]>l[u-21])))
    for name,tab in [('daily',daily),('outcomes',stats),('contribution',rows),('transfers',trans),('episodes',episodes)]:w.rowsave(A,name+'.csv',tab)
    w.finish(A,dict(forward=0));print(w.verified(A))
def separate(t,h):
    v=[]
    for i in t:
        if not v or i>=v[-1]+h:v.append(i)
    return v
if __name__=='__main__':run()
