"""WX23A. Freeze observable trend, retention and concentration features before path testing."""
from .z8_wx22_events import *
from .z8_wx14_lead_r2 import auc
arch23=pre23;pre23=research22('23-energy-r2')
xnames23='exposure budget both vol5 vol21 momentum5 momentum21 dd21 own5 ownVol sectorLev week peak buffer erosion retention timeHigh jointBuffer jointErosion byLeg byDay byPosition byTool narrow spread effort rallyAge weekly monthly reversal'.split()
ynames23='loss overall upside end acctEnd donation lossEvent accountEvent'.split()
short23=list(range(12))
sets23=dict(mean=[],base=short23,cycle=short23+[23,24,25,26,27,28],profit=short23+list(range(12,19)),
    concentration=short23+list(range(19,23)),joint=list(range(29)))
specs23=[(21,5,1,'mix','expand'),(14,5,1,'mix','expand'),(28,5,1,'mix','expand'),(21,5,0,'mix','expand'),
         (21,5,2,'mix','expand'),(21,1,1,'mix','expand'),(21,21,1,'mix','expand'),(21,5,1,'SOXX','expand'),
         (21,5,1,'SMH','expand'),(21,5,1,'mix','rolling')]
def proto23():
    p=read_json(events22/'protocol.json')
    p.update(strategy_id='Z8.WX23A-energy-r2',strategy_version='1.0.1',data_visibility=dict(original=verified(arch23),daily=verified(base22),events=verified(events22),cycles=verified(cycle),assets=verified(source),code=digest(Path(__file__))),
      variants={'Z8.WX23A-'+str(q)+'-'+name+'@1.0.1':dict(spec=sp,features=sel)for q,sp in enumerate(specs23)for name,sel in sets23.items()})
    p['parameters'].update(
      correction='描述性分组也排除跨期未来窗口。原始特征与模型注册不变，第30个方向标识只供核对，没有进入预测。',question='同向敞口较大时，已有盈利的来源集中、价格推进转弱以及正利润的回吐是否对未来损失提供独立信息？若它只能识别高波动、同样预测大涨，或无法比直接敞口和既有回撤提供增量，则不形成减仓方案。',
      outcomes=ynames23,features=xnames23,specs=specs23,models=sets23,
      stock='按J01分仓净对数贡献，过去L期从窗口起点至最高累计值为峰值利润，当前正净贡献为留存，二者差为已交还部分，超过窗口盈利的下跌另列。未来从确认后第d次收盘以后的H期最低累计净贡献衡量下探，第一项V7、第二项全组合。最高值、期末、期初仍有正利润且随后实际交还的部分另列。无事后峰谷进入预测。上次完整目标是保守的敞口快照。原生四腿正贡献、正收益日、四腿持仓、三个工具分别计算平方权重和。资金集中、行业集中、利润来源集中分开。日周月方向用WX15已完成确认，周月不得提前。',
      diagnostic='对所有重大事件用已知峰值之前21期的V7正利润拆分从峰到谷底V7的净损失，按净对数贡献可加。阶段按首次跨10%划分，跨期另核。对全部可用起点另按同向与否、利润正负、是否处在过去L期高点做连续日和非重叠检验，不用峰值倒推减仓点。短期涨跌按同一已完成共同日。',
      workflow='预测从第504个共同日开始，每126期扩窗重训，训练标签终点严格早于首次测试，最近504期作滚动反证。首个特征日126。预测不跨HYPE界线。基准为已知V7方向敞口、预算、双工具、行业5/21动量及波动、V7既有下跌与近期业绩、杠杆、周方向；另有训练均值。固定岭回归，惩罚0.2倍样本量，训练内标准化，裁到正负4。六组、十套时钟和输入均保留，不按历史表现选优。L为14/21/28，H为1/5/21，延后0/1/2，各自改变一项。SOXX、SMH替换行业日动量、日波动及价格推进，不改真实持仓和统一长周期时钟。',
      tests='唯一本轮主检验是21期信息、推迟一收盘、未来5期，完整组相对基准的V7最低累计贡献损失预测均方误差减少。组合下探、V7上涨、净贡献、重大事件、风险方向为反证。按63和126期移动时间块4000次成组抽样，整年撤回、最大1/3贡献块剔除。按126/252期非重叠日历块正反两个方向复核均方误差，非策略Calmar。检验两段、留一币种时期、邻近周期、标的替换及双成本。'
      .replace('留一币种时期、',''))
    p['execution']='t仅见截至该共同收盘的价格、历史损益和上一完整窗口目标。t+1收盘作为观察起点，t+6结束。无小时线择时。独立前瞻为零，未增加交易方案。'
    p['scoring']='两成本主指标对短基准及均值都改善，63与126成块95%下界均为正，两段、撤回最大三块与年度以及至少70%相邻检验同向且组合下探预测不变差才值得立项。仅诊断风险识别，完整策略Calmar、PBO、DSR、敞口匹配与独立前瞻均须后续单独验收。'
    return p
def hhi23(v):
    z=np.maximum(v,0.);q=div22(z,z.sum(1)[:,None])
    return np.sum(q*q,1)
def paths23(z):
    power=np.r_[0.,z['log'][:,1].cumsum()]
    legs=np.vstack([np.zeros(4),(z['credit']*z['link'][:,None]).cumsum(0)])
    np.testing.assert_allclose(legs.sum(1),power,atol=1.e-10)
    return power,legs,np.log(z['nav'])
def history23(z,Z,O,L,market,n):
    P,legs,N=paths23(z);P=P[:n];legs=legs[:n]
    px=O['px'][:n,1 if market=='mix'else 9 if market=='SOXX'else 10]
    def win(x,l):return np.lib.stride_tricks.sliding_window_view(x,l)[126-l+1:]
    def rv(x,l):return np.lib.stride_tricks.sliding_window_view(np.diff(x),l)[126-l:]
    def move(x,l):return x[126:]-x[126-l:n-l]
    def sd(x,l):return rv(x,l).std(1,ddof=1).clip(min=1.e-7)
    i=np.arange(126,n);S=z['sector'][i-1];budget=z['budget'][i-1];pair=z['both'][i-1]
    pv=sd(P,63)*np.sqrt(L);sig=sd(px,63)
    f=win(P,L+1);mx=f.max(1);gain=P[i]-f[:,0];peak=mx-f[:,0]
    remaining=gain.clip(min=0);given=peak-remaining;erosion=mx-P[i]
    ret=div22(remaining,peak);age=np.argmax(f[:,::-1],axis=1)
    absleg=abs(z['w'][i-1]).sum(2);absasset=abs(z['actual'][i-1])
    D=Z['semiD2.0'][i];W=Z['semiW2.0'][i];M=Z['semiM2.0'][i]
    slope=div22(move(px,L),abs(rv(px,L)).sum(1))
    state=np.column_stack([S,budget,pair,np.log(sd(px,5)),np.log(sd(px,21)),div22(move(px,5),sig*np.sqrt(5)),
        div22(move(px,21),sig*np.sqrt(21)),win(P,22).max(1)-P[i],move(P,5),sd(P,21),z['lev'][i-1],W[:,0],
        peak/pv,remaining/pv,given/pv,ret,age/L,S*remaining/pv,S*given/pv,
        hhi23(legs[i]-legs[i-L]),hhi23(rv(P,L)),hhi23(absleg),hhi23(absasset),
        div22(win(px,L+1).max(1)-px[i],sig*np.sqrt(L)),div22(move(px,5)-move(px,L)*5/L,sig*np.sqrt(5)),slope,
        D[:,0]*np.log1p(D[:,1]),W[:,2],M[:,0],D[:,0]])
    assert np.isfinite(state).all()and state.shape==(len(i),len(xnames23))
    diag=np.column_stack([peak,remaining,given,erosion,age,gain,ret])
    return np.vstack([np.full((126,state.shape[1]),np.nan),state]),np.vstack([np.full((126,diag.shape[1]),np.nan),diag])
def targets23(P,N,diag,H,d):
    def path(p):
        a=np.lib.stride_tricks.sliding_window_view(p[d:],H+1)
        return a-a[:,:1]
    a=path(P);b=path(N);loss=-a.min(1);take=np.minimum(diag[:len(a),1],loss)
    return np.c_[loss,-b.min(1),a.max(1),a[:,-1],b[:,-1],take,a[:,-1]<-1.e-10,b[:,-1]<-1.e-10]
def run():
    pre23.mkdir(exist_ok=True);freeze(pre23,proto23());print('sealed',flush=True)
    Z=dict(np.load(cycle/'states.npz'));O=dict(np.load(source/'features.npz'))
    events=[];cells=[];support=[]
    for c in cost:
        z=dict(np.load(base22/(c+'.npz')));P,legs,N=paths23(z);ds=z['dates']
        assert np.array_equal(ds,Z['ds'])and np.array_equal(ds,O['dates'])
        cache={};results={}
        for q,(L,H,d,name,mode)in enumerate(specs23):
            if (L,name)not in cache:
                x,b=history23(z,Z,O,L,name,len(ds))
                for n0 in [505,982,1200]:
                    u,v=history23(z,Z,O,L,name,n0)
                    np.testing.assert_allclose(u,x[:n0],equal_nan=True,atol=1.e-10)
                cache[L,name]=x,b
            x,b=cache[L,name];y=targets23(P,N,b,H,d)
            results.update({'x'+str(q):x,'y'+str(q):y,'b'+str(q):b})
            if q not in (0,1,2):continue
            for ph,l,r in spans:
                ix=np.arange(max(504,l),r-H-d+1)
                ix=ix[~((ix<982)&(ix+H+d>982))]
                for tag,mask in [('all',np.ones(len(P),bool)),('high',b[:,4]==0),('give',(b[:,4]>0)&(b[:,1]>1.e-10)),('below',b[:,1]<=1.e-10)]:
                    if tag=='high':mask=mask&(b[:,1]>1.e-10)
                    for hot in [-1,0,1]:
                        ok=mask[ix]&((x[ix,2]==hot)if hot>=0 else True)
                        sel=ix[ok]
                        if not len(sel):continue
                        for ap,t in enumerate([sel,disjoint(sel,H)]):
                            v=y[t];g0=b[t,1];sum0=g0.sum()
                            cells.append(dict(cost=c,phase=ph,L=L,stage=tag,pair=hot,apart=ap,n=len(t),active=np.sum(np.diff(np.r_[-2,t])>1),exposure=x[t,0].mean(),
                                meanPeak=b[t,0].mean(),bank=g0.mean(),openLoss=b[t,2].mean(),future=v[:,5].mean(),frac=ratio(v[:,5].sum(),sum0),
                                allBack=mean(v[g0>1.e-10,0]>=g0[g0>1.e-10]),**dict(zip(ynames23,v.mean(0)))))
            if q==0:
                for row in data(events22,'events'):
                    if row['book']!='J01'or row['mode']!='continuous'or row['cost']!=c or int(row['level'])<10:continue
                    p,t,h=[int(row[k])for k in ['p','q','h']]
                    if p<L:continue
                    profit=max(0.,P[p]-P[p-L]);loss=max(P[p]-P[t],0.)
                    marks=np.flatnonzero(P[p+1:t+1]<=P[p]-profit)
                    worst=list(ds).index(row['worst'])
                    prev=worst-1
                    prior=abs(z['w'][max(0,p-1)]).sum(1)
                    events.append(dict(cost=c,day=ds[p],phase=row['phase'],trough=ds[t],worst=ds[worst],driver=row['primary'],days=t-p,
                        buffer=profit,v7loss=loss,returned=min(loss,profit),beyond=max(0.,loss-profit),kept=max(0.,profit-loss),
                        spent=ds[p+1+marks[0]]if len(marks)and profit>1.e-10 else None,
                        daysToWorst=worst-p,sector=z['sector'][p],pair=int(z['both'][p]),hhi=hhi23(prior[None,:])[0],
                        net=P[t]-P[p],worstLoss=P[prev]-P[worst],early=P[p]-P[min(p+1,t)],next3=P[min(t+3,h)]-P[t]))
        with np.load(arch23/(c+'.npz'))as before:
            for key,v in results.items():np.testing.assert_allclose(before[key],v,atol=1.e-10,equal_nan=True)
        store(pre23/(c+'.npz'),**results)
        for ph in ['all','pre','post']:
            for driver in ['all','semi']:
                a=[r for r in events if r['cost']==c and (ph=='all'or r['phase']==ph)and(driver=='all'or r['driver']==driver)]
                if not a:continue
                arr=lambda k:np.array([r[k]for r in a])
                support.append(dict(cost=c,phase=ph,driver=driver,n=len(a),profitable=(arr('buffer')>0).sum(),underwater=(arr('beyond')>0).sum(),spent=sum(r['spent']is not None for r in a),
                    returned=arr('returned').sum(),loss=arr('v7loss').sum(),fraction=ratio(arr('returned').sum(),arr('v7loss').sum()),days=np.median(arr('daysToWorst')),early=ratio(arr('early').sum(),arr('v7loss').sum())))
    for k,r in [('events',events),('cells',cells),('support',support)]:rowsave(pre23,k+'.csv',r)
    finish(pre23,dict(specs=len(specs23),prefixes=3,forward=0));print(verified(pre23))
if __name__=='__main__':run()
