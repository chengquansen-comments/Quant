"""WX23C. Prior profit at *all* running highs, not only the ex post top. Matched comparisons."""
from .z8_wx23_walk import *
origin23=research22('23-peaks')
def configC():
    p=read_json(test23/'protocol.json')
    p.update(strategy_id='Z8.WX23C-peaks',strategy_version='1.0.0',data_visibility=dict(ledger=verified(base22),episodes=verified(events22),features=verified(pre23),walk=verified(test23),code=digest(Path(__file__))),
        variants={'Z8.WX23C-'+q+'@1.0.0':q for q in ['allHigh','own','pair','matched','tail','risk']})
    p['parameters'].update(why='事后诊断。WX23A发现主成本V7主导的14轮重大回撤在组合顶部前21期均盈利。改从每个当日已达到连续净值新高的收盘出发，包含第二天继续创新高的起点。到下一次收复或达到10%为止，目标为该轮回撤达10%且最终峰谷V7贡献最负。没有再创新高且未达10%的右删失，跨入篮的峰谷从主样本剔除，已经越线而未修复的来源暂按已知谷底。按峰日分期，14/21/28期正收益、前一日已定同向名义、利润集中、方向敞口一并看。5、15档只作附录。不得把回撤末端标签当成当时信息。',
        matched='同一期、同双工具状态，风险可比对照仅用已完成的前一目标，按行业敞口、V7仓预算、SOXX与SMH均值21波动在每期内的经验秩欧氏距离最近取三个非事件新高。无同组样本留空，允许重复使用对照，跨时间仅作事后混杂检查。另对WX23B可见日，比较同向敞口且正利润创新高的日期与同向已有回吐仍盈利日。每个高点匹配同阶段最近三个风险对照，至少相距21个交易期；按至少5期起点间距再列一次。每个阶段的距离尺度只用于事后匹配。')
    return p
def rank23(x):
    v=np.sort(x)
    return (np.searchsorted(v,x,'left')+np.searchsorted(v,x,'right'))/(2.*len(x))
def compare23(arr,i,j):
    return mean(((arr[i,None]>arr[j][None,:])+.5*(arr[i,None]==arr[j][None,:])).ravel())if len(i)and len(j)else None
def match23(a,b,features,flag,gap):
    for i in a:
        j=b[(flag[b]==flag[i])&(abs(i-b)>=gap)]
        if len(j)<3:continue
        delta=np.sum((features[j]-features[i])**2,axis=1)
        order=np.argsort(delta,kind='stable')[:3]
        yield i,j[order],float(np.sqrt(delta[order]).mean())
def run():
    origin23.mkdir(exist_ok=True);freeze(origin23,configC());print('sealed',flush=True)
    cases=[];support=[];paired=[];checks=[];checkDays=[];profile=[]
    O=dict(np.load(source/'features.npz'));px=O['px'][:,1]
    for c in cost:
        z=dict(np.load(base22/(c+'.npz')));S=dict(np.load(pre23/(c+'.npz')))
        P,legs,Y=paths23(z);ds=z['dates'];n=len(ds);gross=np.r_[0.,z['sector']];budget=np.r_[0.,z['budget']];pair=np.r_[False,z['both']]
        vol=np.r_[np.full(21,np.nan),np.lib.stride_tricks.sliding_window_view(np.diff(px),21).std(1,ddof=1)]
        highs=np.flatnonzero(Y>=np.maximum.accumulate(Y)-1.e-12)
        for L in [21,14,28]:
            positive=np.r_[np.zeros(L),P[L:]-P[:-L]]
            cap=np.zeros(n);cap[L:]=hhi23(legs[L:]-legs[:-L])
            concentration=np.r_[0.,hhi23(abs(z['w']).sum(2))]
            for m in [10,5,15]:
                use=[];outcome=np.zeros(n,bool)
                for t,h0 in zip(highs,np.r_[highs[1:],n]):
                    if t<max(L,21)or t>=n-1:continue
                    r=min(h0,n-1);q=t+int(Y[t:r+1].argmin())
                    depth=-np.expm1(Y[q]-Y[t]);hit=depth>=m*.01
                    if t<982<q or (h0==n and not hit):continue
                    a=z['log'][t:q].sum(0)
                    driver=names21[int(a.argmin())]if hit else 'none'
                    outcome[t]=driver=='semi';use.append(t)
                    cases.append(dict(cost=c,L=L,cut=m,day=ds[t],i=t,phase=phase_name(t),next=ds[h0]if h0<n else None,trough=ds[q],depth=depth,hit=int(hit),driver=driver,positive=positive[t],pair=int(pair[t]),sector=gross[t],capital=budget[t],byLeg=cap[t],byPosition=concentration[t]))
                for ph,l,h in spans:
                    ix=np.array([t for t in use if l<=t<h],int);ok=outcome[ix]
                    a=ix[ok];b=ix[~ok];hot=positive[ix]>1.e-10
                    tag=dict(cost=c,L=L,cut=m,phase=ph)
                    support.append(dict(**tag,n=len(ix),events=len(a),gains=hot.sum(),joint=sum(ok&hot),coverage=mean(hot),hitRate=mean(ok),precision=mean(ok[hot]),recall=mean(hot[ok]),pairCount=pair[ix].sum(),
                     byGain=compare23(positive,a,b),bySector=compare23(gross,a,b),byLeg=compare23(cap,a,b),byPosition=compare23(concentration,a,b)))
                    if ph=='all'or m!=10:continue
                    rr=np.zeros((n,3));rr[ix]=np.column_stack([rank23(v[ix])for v in [gross,budget,vol]])
                    for t,j,dist in match23(a,b,rr,pair,1):
                        v=dict(**tag,day=ds[t],control='/'.join(ds[j]),distance=dist)
                        for key,item in [('earned',positive),('sector',gross),('budget',budget),('legHHI',cap),('positionHHI',concentration)]:
                            v[key]=item[t];v[key+'Ref']=item[j].mean();v[key+'Dif']=item[t]-item[j].mean()
                        paired.append(v)
        for q in [0,1,2]:
            x=S['x'+str(q)];b=S['b'+str(q)];y=S['y'+str(q)]
            for ph,l,h in spans[1:]:
                ids=np.arange(max(504,l),h-5)
                keep=ids[(x[ids,2]>0)&(b[ids,1]>1.e-10)]
                top=keep[b[keep,4]==0];other=keep[b[keep,4]>0]
                features=np.zeros((n,3));features[keep]=np.column_stack([rank23(v[keep])for v in [gross,budget,vol]])
                for apart in [0,1]:
                    sample=disjoint(top,5)if apart else top
                    control=disjoint(other,5)if apart else other
                    tags=dict(cost=c,L=specs23[q][0],phase=ph,apart=apart)
                    ix=list(match23(sample,control,features,pair,21))
                    if not ix:continue
                    a=np.array([v for v,j,d in ix]);bb=np.stack([j for v,j,d in ix])
                    one=np.c_[gross,budget,vol][:len(y)]
                    metrics=np.c_[one,y];keys=['direction','budget','vol']+ynames23
                    summary=dict(**tags,count=len(a),unique=len(np.unique(bb)),distance=np.mean([d for v,j,d in ix]))
                    for tagA,vals in [('high',metrics[a].mean(0)),('ref',metrics[bb].mean((0,1))),('diff',(metrics[a]-metrics[bb].mean(1)).mean(0))]:
                        summary.update({tagA+'_'+key:v for key,v in zip(keys,vals)})
                    for i,j,d0 in ix:
                        checkDays.append(dict(**tags,day=ds[i],ref='/'.join(ds[j]),distance=d0,low=y[i,0],refLow=y[j,0].mean(),up=y[i,2],refUp=y[j,2].mean(),end=y[i,3],refEnd=y[j,3].mean()))
                    checks.append(summary)
        for ph,l,h in spans:
            for L in (21,14,28):
                rows=[r for r in paired if r['cost']==c and r['L']==L and (r['phase']==ph or ph=='all')]
                if rows:profile.append(dict(cost=c,L=L,phase=ph,n=len(rows),**{n:mean([r[n]for r in rows])for n in ['distance','earnedDif','sectorDif','budgetDif','legHHIDif','positionHHIDif']}))
    for k,r in [('highs',cases),('frequency',support),('matched',paired),('paired',profile),('compare',checks),('controls',checkDays)]:rowsave(origin23,k+'.csv',r)
    finish(origin23,dict(controls=len(checkDays),forward=0));print(verified(origin23))
if __name__=='__main__':run()
