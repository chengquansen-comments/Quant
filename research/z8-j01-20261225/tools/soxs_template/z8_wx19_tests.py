"""WX19 retrospective falsifications: realization, overlap, relative risk, sparse source events, and active satellite spells."""
from .z8_wx19_power import *
from . import z8_wx19_power as scoring
review=R/'z8-wx19-tests_20261226'
def spell_tables(c,a,b,z):
    # Attributed satellite P&L including trading costs, with all required V7 scale debits kept in the matched cash ledger.
    raw=a['book'];ds=z['ds'];n=len(ds)-1
    assets=b['parts'].sum(1)
    np.testing.assert_allclose(assets,raw[:,3]+raw[:,16],atol=1.e-7)
    cash=np.log1p((raw[:,0]-assets)/size);actual=np.log1p(raw[:,0]/size)
    incremental=actual-cash
    live=raw[:,5]>1.e-6
    boundaries=np.flatnonzero(np.diff(np.r_[0,live.astype(int),0])).reshape(-1,2)
    flag=np.zeros(n,int);rows=[]
    for l,r in boundaries:
        # r is the first interval ending flat. Include its liquidation.
        end=min(r+1,n);flag[l:end]+=1
        if not l:role='initial'
        else:
            hit=z['D'][l,:2,4]
            role='warmup' if min(hit)<0 else str(sum(hit))
        rows.append(dict(cost=c,start=ds[l],last=ds[end],i=l,end=end,phase=range_name(l,end),length=end-l,open=int(l==0 or r==n),
              metal=role,net=sum(assets[l:end]),capital=raw[l:end,4].mean()/size,used=raw[l:end,5].mean()/size,log=sum(incremental[l:end]),
              contribution=sum(b['log'][l:end,2]),max_use=max(raw[l:end,5])/size,core=sum(b['log'][l:end,:2].sum(1))))
    assert max(flag)<=1 and np.max(abs(assets[flag==0]),initial=0.)<1.e-6
    np.testing.assert_allclose(sum(q['log']for q in rows),incremental.sum(),atol=1.e-9)
    attr=[]
    for ph,l,h in spans:
        obs=[q for q in rows if not q['open']and (ph=='all'or q['phase']==ph)]
        pos=sorted([q['log']for q in obs if q['log']>0],reverse=True)
        base=dict(cost=c,phase=ph,n=len(obs),won=len(pos),med=quant([q['length']for q in obs],.5),net=assets[l:h].sum(),resize=raw[l:h,16].sum(),actual=raw[l:h,3].sum(),log=sum(incremental[l:h]),
            episode=sum(q['log']for q in obs),omit3=sum(q['log']for q in obs)-sum(pos[:3]),share=ratio(sum(pos[:3]),sum(pos)))
        attr.append(base)
    return rows,attr
def simple(src,grp,y,index,h):
    # Condition only on information available at the origin. Both models use identical eligible observations.
    pred=np.zeros((len(grp),2,y.shape[1]));trained=np.zeros(len(grp),bool)
    for i in range(504,len(grp)-21,126):
        train=index[index+21<i];future=index[(index>=i)&(index<i+126)]
        if not len(train)or not len(future):continue
        assert max(train)+21<min(future)
        m=y[train].mean(0);trained[future]=True
        for g in np.unique(grp[future]):
            take=train[grp[train]==g];p=(y[take].sum(0)+21*m)/(len(take)+21)
            for f in [0,1]:
                same=take[src[take]==f];t=future[(grp[future]==g)&(src[future]==f)]
                pred[t,0]=p;pred[t,1]=(y[same].sum(0)+21*p)/(len(same)+21)
    return pred,trained
def run():
    review.mkdir(exist_ok=True)
    p=read_json(forecast/'protocol.json')
    p.update(strategy_id='Z8.WX19-tests',data_visibility=dict(forecast=verified(forecast),ledger=verified(panel),code=digest(Path(__file__))))
    p['parameters'].update(reason='事后验证。直接任务是检验跨仓接续。避免把主动调拨、估值变化、退出确认与后续增仓混算。先在三仓的有无持仓、周方向和火三项分层中，按一组21期先验向上级均值收缩，比较加信号前后的时序误差。信号为火退或净减兑现。另看同期历史不重叠事件、剔除年份、按接收仓预算标准化的已有名义与第三仓完整进出。',sensitivity='长窗V7名义变化含市场漂移和倍率。V7的去预算变化用扣除预留、份额及增强倍率的目标倍率作敏感性，不冒充真实成交。第三仓净结果为同每日预留与相同核心损益下剔除第三仓交易净损益，保留缩放费用。剔除利润最高三段是归因，不是重放变更策略。')
    p['scoring']='二次验证不追认样本外。若火退、释放现象没有跨段、跨成本、跨计量重复，或主要来自名义变化，不主张轮动预测。'
    freeze(review,p)
    horizon=[];roll=[];withdraw=[];budget=[];summary=[];capital=[];records=[];outputs=[];formation=[];joint=[]
    for c in cost:
        Z,a,b=inputs(c);z=dict(np.load(rolesdir/(c+'.npz')));z.update(Z);ds=z['ds']
        f,t=future_values(z,a,b);idx=valid(z,'D',126,1300)
        spells,attributes=spell_tables(c,a,b,z);records+=spells;summary+=attributes
        for r in data(panel,'transfers'):
            if r['cost']!=c:continue
            i=int(r['i']);delta0=float(r['delta']);j=int(delta0<0)
            net=z['net'][i+5]-z['net'][i]
            later=z['power'][i+21]-z['power'][i]
            capital.append(dict(**r,receiver=sleeves[j],direction=sleeves[1-j]+'-'+sleeves[j],implied=abs(delta0)*float(r['base']),
                change5=net[j],gain21=later[j],other=later[1-j],portfolio=later.sum(),cross=int(i<982<i+21)))
        ref=b['budget'][:,1]*a['book'][:,23]
        norm=np.r_[0.,a['book'][:,7]/ref]
        for j,k in pairs:
            receiver=masks(z,k,'D')
            out=np.c_[f['increase'][:,k],f['profit'][:,k],f['credit'][:,k]]
            for cause,(src,cond) in conditions(z,'D',j).items():
                if cause=='metal':continue
                meta=dict(cost=c,source=sleeves[j],receiver=sleeves[k],cause=cause)
                pool=idx[cond[idx]]
                probs,trained=simple(src,receiver,out,pool,21)
                for ph,l,h in spans:
                    ids=idx[(idx>=l)&(idx+21<=h)]
                    test=ids[trained[ids]]
                    for event in (0,1):
                        tt=test[src[test]] if event else test
                        if not len(tt):continue
                        sq=(probs[tt]-out[tt,None,:])**2
                        baseline=sq[:,0,:].mean(0);delta0=baseline-sq[:,1,:].mean(0)
                        roll.append(dict(**meta,phase=ph,event=event,n=len(tt),**{s:ratio(d,b0) for s,d,b0 in zip(['growth','earn','credit'],delta0,baseline)}))
                    # Disjoint outcomes with the same calendar index for treated and controls.
                    grid=disjoint(ids[cond[ids]],21)
                    m,a1,a0=fair(grid,src,cond,receiver,out)
                    horizon.append(pack(dict(**meta,phase=ph),m,a1,a0,['increase','profit','credit']))
                    if k==1 or j==1:
                        sw=src.copy();Y=out.copy()
                        if k==1:Y[:,0]=tuples(norm,5)>1.e-9
                        if j==1 and cause=='release':sw=np.r_[False,np.diff(norm)<-1.e-9]
                        m,a1,a0=fair(ids,sw,cond,receiver,Y)
                        budget.append(pack(dict(**meta,phase=ph),m,a1,a0,['increase','profit','credit']))
                    if ph=='all':
                        for y in sorted(set(d[:4]for d in ds[ids])):
                            use=ids[np.array([ds[i][:4]!=y and ds[i+21][:4]!=y for i in ids])]
                            m,a1,a0=fair(use,src,cond,receiver,out)
                            withdraw.append(pack(dict(**meta,year=y),m,a1,a0,['increase','profit','credit']))
                # Episode timing around the source. Negative offsets are descriptive only.
                for label,interval in [('before',(-5,0)),('after',(0,5)),('next',(5,10))]:
                    u,v=interval
                    Y=np.zeros((len(ds),2))
                    Y[idx,0]=(z['net'][idx+v,k]-z['net'][idx+u,k])>1e-5
                    Y[idx,1]=z['power'][idx+v,k]-z['power'][idx+u,k]
                    m,a1,a0=fair(idx,src,cond,receiver,Y)
                    formation.append(pack(dict(**meta,window=label),m,a1,a0,['increase','credit']))
        # A realistic claim of traceable reallocation requires transfer identification. This is just a coincident capacity upper bound.
        for ph,l,h in spans:
            use=np.arange(l,h-1);tr=a['trace']
            net_c=a['book'][use,4]-a['book'][use+1,4]
            returned=np.minimum((tr[use,2]-tr[use,3]).clip(min=0)*size,tr[use,5])
            matched=np.minimum(net_c.clip(min=0),returned)
            for j in [0,1]:
                alloc=matched*b['shares'][use+1,j]
                uptake=(b['add'][use+1,j]-b['reduce'][use+1,j]).clip(min=0)
                joint.append(dict(cost=c,phase=ph,receiver=sleeves[j],scheduled=sum(alloc),opportunities=sum(alloc>.01),
                 overlap=sum(np.minimum(uptake,alloc)),same=sum((alloc>.01)&(uptake>.01)),used=ratio(sum(np.minimum(uptake,alloc)),sum(alloc))))
    for name,r in [('transfers',capital),('paired',horizon),('excluded_year',withdraw),('simple',roll),('scale',budget),('spells',records),('attribution',summary),('timing',formation),('upper',joint)]:rowsave(review,name+'.csv',r)
    finish(review,dict(samples=len(records),forward=0));print(verified(review))
if __name__=='__main__':run()
