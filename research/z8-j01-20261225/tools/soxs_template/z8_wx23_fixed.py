"""WX23E. Post hoc refutation: only at an observable portfolio high, with a fixed future window."""
from .z8_wx23_nearby import *
high23=research22('23-fixed')
def protoE():
    p=read_json(near23/'protocol.json')
    p.update(strategy_id='Z8.WX23E-fixed',data_visibility=dict(parent=verified(near23),source=verified(base22),engine=digest(Path(__file__).with_name('z8_wx23_walk.py')),code=digest(Path(__file__))),
        variants={'Z8.WX23E-'+k+'@1.0.0':k for k in ['mean','risk','gain14','gain21','gain28','gainSolo','diverse']})
    p['parameters'].update(reasonE='WX23D的0.825是事后新高事件的原始排序，可能仅识别行情尺度。以当时已经达到的历史组合高水位筛选，逐日核对，含所有后续新高及快速回落，不用未来事件标签选样本。只检验一个额外变量，即V7近21期净对数贡献，14与28期反证。每日以已完成的前一目标、预算、同向工具、近21期行业波动为风险对照。正贡献分散度为附加反证，不择优。起始训练须有28期，504期起每126期重估，标签严格成熟。历史反证，非独立确认。',
        retest='固定从t+1收盘后5期为主。另1和21期、当天或晚一收盘。预测下探、组合下探、上涨和期末；从早端去重和按固定63期起点簇整体重采样5000次，撤销最大1、3块及年度。若全期、前后段、邻域、独立块检验不一致，不给出仓位建议。')
    return p
def run():
    high23.mkdir(exist_ok=True);freeze(high23,protoE());print('sealed',flush=True)
    scores=[];audit=[];forecast=[];folds=[];trials=[];truth=[];coverage=[]
    table22=data(events22,'events')
    px=np.load(source/'features.npz')['px'][:,1]
    vol=np.r_[np.zeros(21),np.lib.stride_tricks.sliding_window_view(np.diff(px),21).std(1,ddof=1)]
    for c in cost:
        z=dict(np.load(base22/(c+'.npz')));P,legs,N=paths23(z);ds=z['dates']
        peaks=np.flatnonzero(N>=np.maximum.accumulate(N)-1.e-12);peaks=peaks[peaks>=28]
        X=np.column_stack([np.r_[0,z['sector']],np.r_[0,z['budget']],np.r_[0,z['both']],vol,*[np.r_[np.zeros(w),P[w:]-P[:-w]]for w in [14,21,28]],
            np.r_[np.zeros(21),1-hhi23(legs[21:]-legs[:-21])]])
        family=dict(mean=[],risk=list(range(4)),gain14=[0,1,2,3,4],gain21=[0,1,2,3,5],gain28=[0,1,2,3,6],gainSolo=[5],diverse=[0,1,2,3,7])
        for H,d in [(5,1),(1,1),(21,1),(5,0),(5,2)]:
            ok=peaks[(peaks+H+d<=1300)&~((peaks<982)&(peaks+H+d>982))]
            y=targets23(P,N,np.zeros((len(P),2)),H,d)
            out=np.full((len(family),*y.shape),np.nan)
            for t in range(504,len(y),126):
                tr=ok[ok+H+d<t];te=ok[(ok>=t)&(ok<t+126)]
                if not len(te):continue
                assert tr[-1]+H+d<te[0]
                folds.append(dict(cost=c,H=H,d=d,t=t,n=len(tr),mature=tr[-1]+H+d,first=te[0],last=te[-1],tests=len(te)))
                for m,cols in enumerate(family.values()):out[m,te]=forecast23(X,y,te,tr,cols)
            for ph,l,h in spans:
                ids=ok[(ok>=max(l,504))&(ok+H+d<=h)]
                for apart in [0,1]:
                    r=disjoint(ids,H)if apart else ids
                    if not len(r):continue
                    assert np.isfinite(out[:,r]).all()
                    e=(out[:,r]-y[r])**2
                    # Phase-local, fixed 63-origin blocks with original date indices.
                    group=np.where(r<982,(r-504)//63,100+(r-982)//63)
                    groups=np.unique(group)
                    for m,name in enumerate(family):
                        tags=dict(cost=c,phase=ph,H=H,d=d,apart=apart,model=name,n=len(r),groups=len(groups))
                        val=(e[1]-e[m]).mean(0)/np.maximum(e[1].mean(0),1.e-16)
                        scores.append(dict(**tags,betterMean=1-e[m,:,0].sum()/e[0,:,0].sum(),**dict(zip(ynames23[:5],val[:5]))))
                        if H!=5 or d!=1 or name!='gain21'or apart:continue
                        delta=e[1,:,0]-e[m,:,0];base=e[1,:,0]
                        impact=np.array([delta[group==u].sum()for u in groups]);w=np.array([base[group==u].sum()for u in groups])
                        rng=np.random.default_rng(230523)
                        ix=rng.integers(0,len(groups),(5000,len(groups)));gain=div22(impact[ix].sum(1),w[ix].sum(1))
                        order=groups[np.argsort(-impact,kind='stable')]
                        def remain(n):return ratio(delta[~np.isin(group,order[:n])].sum(),base[~np.isin(group,order[:n])].sum())
                        audit.append(dict(**tags,loss=val[0],lo=np.quantile(gain,.025),hi=np.quantile(gain,.975),drop1=remain(1),drop3=remain(3)))
                        yr=np.array([q[:4]for q in ds[r]])
                        for year in sorted(set(yr)):
                            u=yr!=year
                            if u.any():trials.append(dict(**tags,omit=year,left=u.sum(),loss=ratio(delta[u].sum(),base[u].sum())))
                        if ph=='all':
                            for j,i in enumerate(r):
                                forecast.append(dict(cost=c,i=i,day=ds[i],phase=phase_name(i),cluster=group[j],prior=X[i,5],risk=out[1,i,0],gain=out[m,i,0],observed=y[i,0],upside=y[i,2],end=y[i,3],delta=delta[j]))
        for L in [14,21,28]:
            gain=P[peaks]-P[peaks-L]
            for ph,l,h in spans:
                for j in range(1,len(peaks)):
                    i=peaks[j];k=peaks[j-1]
                    if not l<=k<i<h or i-k>21:continue
                    ev=next((r for r in table22 if r['book']=='J01'and r['cost']==c and r['mode']=='continuous'and int(r['p'])==i),None)
                    severe=bool(ev and int(ev['level'])>=10 and ev['primary']=='semi')
                    truth.append(dict(cost=c,L=L,phase=ph,day=ds[i],target=int(severe),higher=int(gain[j]>gain[j-1]),before=ds[k]))
                d0=[q for q in truth if q['cost']==c and q['L']==L and q['phase']==ph]
                for level in [0,1]:
                    a=[q for q in d0 if q['target']==level]
                    coverage.append(dict(cost=c,L=L,phase=ph,hazard=level,n=len(a),raised=sum(q['higher']for q in a),rate=mean([q['higher']for q in a])))
    for k,r in [('scores',scores),('bands',audit),('folds',folds),('forecasts',forecast),('omit',trials),('pairs',truth),('comparison',coverage)]:rowsave(high23,k+'.csv',r)
    finish(high23,dict(n=len(forecast),forward=0));print(verified(high23))
if __name__=='__main__':run()
