"""WX19. Compare six directional handoffs and the joint behavior of the two core sleeves."""
from .z8_wx18_functions import *
from . import z8_wx18_functions as flow18
from itertools import permutations
pairs=list(permutations(range(3),2))
def periods_at(z,tf):
    return np.flatnonzero((z[tf+'i']==np.arange(len(z['ds'])))&(np.arange(len(z['ds']))>=21))
def fair(ix,s,condition,bins,out,draw=False):
    # Standardize within comparable receiver states. Never use outcome in the match.
    v=ix[condition[ix]];g=bins[v];yes=s[v]
    z=out[v];n=z.shape[1]
    b1=np.zeros(n);b0=np.zeros(n);den=0;cells=0
    for j in np.unique(g):
        u=(g==j)&yes;w=(g==j)&~yes
        if not (u.any()and w.any()):continue
        a=min(sum(u),sum(w));cells+=1;den+=a;b1+=a*z[u].mean(0);b0+=a*z[w].mean(0)
    meta=dict(origins=len(v),treated=int(yes.sum()),base=int((~yes).sum()),common=den,cells=cells)
    return meta,(b1/den if den else [None]*n),(b0/den if den else [None]*n)
def ci(ix,x,cond,group,y,block=63):
    # Resample entire chronological blocks including dates with no event. Recompute common support.
    start=ix[0];stop=ix[-1]+1;n=stop-start
    rng=np.random.default_rng(1819);d=(n+block-1)//block;pos=rng.integers(0,n,(3000,d));lens=np.full(d,block);lens[-1]=n-(d-1)*block
    use=np.zeros(len(x),bool);use[ix]=True
    def res(a):
        v=a[start:stop];cs=np.r_[0.,np.cumsum(np.r_[v,v[:block]])]
        return (cs[pos+lens]-cs[pos]).sum(1)
    denom=np.zeros(len(pos));delta=denom.copy()
    for j in np.unique(group[ix]):
        mask=use&cond&(group==j)
        a=mask&x;b=mask&~x
        if not(a.any()and b.any()):continue
        na=res(a);nb=res(b);amt=np.minimum(na,nb)
        denom+=amt;delta+=amt*(res(a*y)/na.clip(min=1)-res(b*y)/nb.clip(min=1))
    sims=delta[denom>0]/denom[denom>0];return dict(block=block,draws=len(sims),lo=quant(sims,.025),hi=quant(sims,.975))
def tuples(z,h):
    s=np.zeros_like(z,dtype=float);s[:-h]=z[h:]-z[:-h]
    return s
def fwd(z,h,fun):
    v=np.zeros(len(z));v[:-h]=fun(np.lib.stride_tricks.sliding_window_view(z,h+1),axis=1)
    return v
def future_values(z,a,b):
    p=z['power'];net=z['net'];n=len(p)
    # Cash control keeps the same daily reserve, fee for changing the V7 scale, and both realized core legs.
    b0=a['book'];r=b0[:,0]/size
    cash=delta(np.log1p(r-(b0[:,3]+b0[:,16])/size))
    log=delta(np.log1p(r))
    np.testing.assert_allclose(log,np.log(a['nav']/a['nav'][0]),atol=1.e-10)
    next5=tuples(net,5)/size
    # All cuts are taken at the end of the observation, never inside the following window.
    x=dict(increase=next5>1.e-8,more=next5,profit=tuples(p,21)>1.e-10,credit=tuples(p,21),credit5=tuples(p,5),asset=tuples(z['market'],21))
    y=dict(rel=tuples(log,21),third=x['credit'][:,2],netcash=tuples(log-cash,21),gain=x['increase'][:,2],marginal=tuples(z['reserved'],5),
       request=tuples(delta(z['release'][1:]),5)/size,down=1-np.exp(fwd(log,21,np.min)-log),pressure=fwd(z['pressure'],21,np.max))
    # Include intervening weekends in drawdowns from the common-close origin.
    d=z['ds'];D=np.array([(date.fromisoformat(v)-date.fromisoformat(d[0])).days for v in d])
    dd=np.zeros(n);cashdd=np.zeros(n);swing=np.zeros(n);stale=np.zeros(n)
    for i in range(n-21):
        v=a['cal'][D[i]:D[i+21]+1]
        dd[i]=risk(v)['dd']
        cashdd[i]=risk(np.exp(cash[i:i+22]))['dd']
        swing[i]=risk(a['nav'][i:i+22])['dd']
        stale[i]=max(0.,max(z['pressure'][i+1:i+22]))
    y.update(dd=dd,dd_cash_delta=swing-cashdd,peak=stale,ultra=stale>=.85)
    return x,y
def valid(z,tf,l,r):
    t=periods_at(z,tf);t=t[1:]
    return t[(t>=l)&(t+21<=r)&~((t<982)&(t+21>982))]
def pack(tag,meta,v,u,fields):
    q=dict(**tag,**meta)
    for k,y,x in zip(fields,v,u):q.update({k+'_yes':y,k+'_no':x,k+'_delta':y-x if y is not None else None})
    return q
def masks(z,k,tf,g=2.):
    # The receiving account's own profitability, inventory and prior market clock form the strata.
    a=z[tf][:,k]
    held=(z['gross'][:,k]>1.e-7)
    return 4*held+2*(market(z,k,'W',g)>0)+(a[:,2]==1)
def conditions(z,tf,j):
    pt=periods_at(z,tf)
    prior=np.zeros(len(z['ds']),bool);prior[pt[1:]]=z[tf][pt[:-1],j,2]==1
    old=np.zeros_like(prior);old[pt[1:]]=z['gross'][pt[:-1],j]>1.e-7
    flags=z[tf][:,j];vals=z[tf+'v'][:,j]
    return dict(fade=(prior&(flags[:,2]==0),prior),release=((flags[:,4]==1)&(vals[:,2]< -1.e-5)&(vals[:,1]<1.e-5),old),
                metal=((flags[:,4]==1),old))
def run():
    relay.mkdir(exist_ok=True);p=read_json(rolesdir/'protocol.json')
    p.update(strategy_id='Z8.WX19-relay',variants={f'Z8.WX19-{sleeves[i]}-{sleeves[j]}@1.0.0':'跨仓活动'for i,j in pairs},data_visibility=dict(panel=verified(panel),clocks=verified(rolesdir),script=digest(Path(__file__))))
    p['parameters'].update(question='任一仓火由有到无，另一仓随后是否有木与火。另看金及已完成净退出。两核心同火的承载风险、同金后第三仓的净贡献及回收压力分别研究。',matched='以截至t已完成的同级别状态为源。火退对照上期有火且本期仍有火；金与兑现退出对照上期有实仓但本期没有对应状态。兑现指当期净减请求、净退出为正且无卖出余量。V7长期仅有目标名义变化，不能解释为实际到账。按接收仓是否有名义、当前同级火、当时周级市场方向分为8层，层内有双组才按较小组起点数加权。以随后5期净新增和随后21期净正贡献、对数贡献为主。不跨982，不读未来标签，双成本两段与三种周期，日级用63/126共同日连续块复抽各3000次，另列21期内仅首个事件。',joint='第一项为两核心同时火对单火；第二项为同时金对单金。按当时总名义相对此前126期中位数、合成周方向与第三仓是否占用分层。另列不分层结果。归因保留全部实际核心路径与第三仓预算，把第三仓资产净盈亏置零而保留V7缩放费用。不是可用现金或新策略回测。')
    p['scoring']='主看日级火衰后另一核心的净增加和对数贡献，六条方向全部列出。不比较单个窗口最优。不重叠起点、日期块、双成本、两段、已完成周月作反证。无独立样本外。'
    freeze(relay,p)
    all0=[];confidence=[];events=[];joint=[];con=[];individual=[];natural=[]
    for c in cost:
        Z,a,b=inputs(c);z=dict(np.load(rolesdir/(c+'.npz')));z.update(Z);d=z['ds']
        f,t=future_values(z,a,b);n=len(d)
        gross=z['gross'].sum(1);above=np.zeros(n,bool)
        for i in range(126,n):above[i]=gross[i]>np.median(gross[i-126:i])
        levels0=4*above+2*(z['mixW2.0'][:,0]>0)+(z['gross'][:,2]>1.e-7)
        for tf in periods:
            for j,k in pairs:
                keys=list(f);y=np.column_stack([f[s][:,k]for s in keys]);bins=masks(z,k,tf)
                for cause,(x,cond)in conditions(z,tf,j).items():
                    for ph,l,h in spans:
                        ix=valid(z,tf,l,h)
                        if not len(ix):continue
                        info=dict(cost=c,phase=ph,clock=tf,source=sleeves[j],receiver=sleeves[k],cause=cause)
                        meta,m,u=fair(ix,x,cond,bins,y)
                        all0.append(pack(info,meta,m,u,keys))
                        a1=ix[x[ix]&cond[ix]];b1=ix[~x[ix]&cond[ix]]
                        for side,sel in [('event',a1),('control',b1)]:
                            for non,chosen in [(0,sel),(1,disjoint(sel,21))]:
                                natural.append(dict(**info,side=side,apart=non,n=len(chosen),**{tag:mean(y[chosen,idx])for idx,tag in enumerate(keys)}))
                        if ph=='all':
                            for i in a1:
                                events.append(dict(**info,i=i,known=d[i],to=d[i+21],group=bins[i],source_out=-z[tf+'v'][i,j,2],
                                    **{tag:y[i,idx]for idx,tag in enumerate(keys)}))
                        if tf=='D' and cause in ['fade','release']:
                            for w in [63,126]:
                                for label in ['increase','credit']:
                                    confidence.append(dict(**info,name=label,**ci(ix,x,cond,bins,y[:,keys.index(label)],w)))
            for case,j in [('fire',2),('metal',4)]:
                a0=(z[tf][:,:2,j]==1).sum(1)
                keys=list(t);y=np.column_stack([t[q]for q in keys]);cond=a0>0;x=a0==2
                for ph,l,h in spans:
                    ix=valid(z,tf,max(126,l),h)
                    if not len(ix):continue
                    info=dict(cost=c,phase=ph,clock=tf,case=case)
                    meta,m,u=fair(ix,x,cond,levels0,y)
                    joint.append(pack(info,meta,m,u,keys))
                    for tier in (0,1,2):
                        sub=ix[a0[ix]==tier]
                        for non,selected in [(0,sub),(1,disjoint(sub,21))]:
                            individual.append(dict(**info,count=tier,apart=non,n=len(selected),gross=mean(gross[selected]),pressure0=mean(z['pressure'][selected]),
                                **{label:mean(y[selected,q])for q,label in enumerate(keys)}))
                    if tf=='D':
                        for w in [63,126]:
                            for label in ['dd','down','peak','ultra']if case=='fire'else ['gain','netcash','dd_cash_delta','request']:
                                con.append(dict(**info,name=label,**ci(ix,x,cond,levels0,y[:,keys.index(label)],w)))
    for name,items in [('pairs',all0),('confidence',confidence),('events',events),('unmatched',natural),('core',joint),('groups',individual),('core_blocks',con)]:rowsave(relay,name+'.csv',items)
    finish(relay,dict(comparisons=len(all0),forward=0));print(verified(relay))
if __name__=='__main__':run()
