"""Post-hoc, additive attribution of competition, fees and lead-lag exposure. Does not alter targets."""
from .z8_muk_merge import *
analysisC=home/'21-flow'
def run():
    if sealed(analysisC):return
    assert sealed(integrated)
    freeze(analysisC,[integrated,metricsC],dict(scope='事后解释。按期初已完成的加密子仓上一期净损益和本期是否申请半导体增强划分。以MS246S同窗净损益作差，单列转移申请、第三仓回收、在途及半导体审批。分析所用阶段、盈亏符号均不影响信号。'))
    try:
        audit=[];daily=[];payer=[]
        for mode in modes:
            for c in costs:
                y=book(c,G,mode)
                for k in variants:
                    x=book(c,k,mode);tr=x['transfer'];u=x['priority'];credit=x['releaseRisk']
                    assert np.max(tr[:,10]-tr[:,8])<1.e-8
                    assert np.all((tr[:,9]<1.e-10)|(tr[:,5]<=.85+1.e-9))
                    assert np.max(abs(tr[:,9]-(tr[:,2]-tr[:,1])*tr[:,0]))<1.e-8
                    assert np.min(np.minimum(u[:,7],u[:,8]))>=-1.e-9
                    assert np.max(abs(u[:,3]-u[:,4]-u[:,7]-u[:,8]))<1.e-8
                    same=x['goal'][:,4:];ref=y['goal'][:,4:]
                    amount=abs(same).sum(1)-abs(ref).sum(1)
                    sig=tr[:,9]>1.e-10
                    change=x['rows'][cut:,:3]-y['rows'][cut:,:3]
                    delta=np.diff(np.log(x['nav'][cut:]/y['nav'][cut:]))
                    previous=np.r_[0.,x['rows'][cut:-1,0]]
                    for i in range(len(sig)):
                        daily.append(dict(key=k,cost=c,mode=mode,date=dates[i+cut],nextClose=dates[i+cut+1],request=tr[i,9],budget=tr[i,8],risk=tr[i,10],strong=tr[i,3],approvedMultiplier=x['approval'][i,12],parentMultiplier=y['approval'][i,12],old3=x['prior'][i],desired3=x['third'][i],bank3=x['book'][i,4]/S,owed=x['decision'][i,22],sectorDifference=amount[i],cryptoPrevious=previous[i],crypto=change[i,0]*S,semi=change[i,1]*S,third=change[i,2]*S,log=delta[i]))
                    for ph in ['actual','dual','post','earlyClean','late','native94','may']:
                        l,h=phases[ph] if ph!='may'else (dates.index('2026-05-11'),dates.index('2026-05-18'))
                        ix=np.arange(l-cut,h-cut)
                        lost=previous<0.
                        for tag,flag in [('all',np.ones_like(sig)),('gain',sig&~lost),('loss',sig&lost),('idle',~sig),('increase',sig&(amount>1.e-8))]:
                            j0=ix[flag[ix]]
                            val=change[j0].sum(0)*S
                            audit.append(dict(key=k,cost=c,mode=mode,phase=ph,group=tag,n=len(j0),higher=sum(amount[j0]>1.e-8),lower=sum(amount[j0]<-1.e-8),asks=sum(tr[j0,9]>1.e-10),maxEstimate=max(tr[j0,5],default=0.),crypto=val[0],semi=val[1],third=val[2],total=sum(val),log=sum(delta[j0]),turn=(x['turn'][cut+j0]-y['turn'][cut+j0]).sum()))
                        v=change[ix].sum(0)*S
                        fee=(x['book'][ix]-y['book'][ix]).sum(0)
                        q0=x['rows'][l:h,7];q1=y['rows'][l:h,7]
                        refcore=y['rows'][l:h,:2].sum(1)*(1.-q0)/(1.-q1)
                        observed=x['rows'][l:h,:2].sum(1)
                        hold=x['rows'][l:h,2]
                        logCore=np.log1p(observed+hold).sum()-np.log1p(refcore+hold).sum()
                        payer.append(dict(key=k,cost=c,mode=mode,phase=ph,crypto=v[0],semi=v[1],third=v[2],net=sum(v),transferDiff=fee[16],feeDiff=fee[14]+fee[16]+fee[17],fundingDiff=fee[15],reserveDiff=(q0-q1).mean(),assetChange=sum(x['assets'][ix]!=y['assets'][ix]),samePark=np.expm1(logCore),remaining=np.expm1(sum(delta[ix])-logCore)))
        csvout(analysisC,'groups',audit);csvout(analysisC,'daily',daily);csvout(analysisC,'cash',payer);end(analysisC,diagnostic=True)
    except Exception:fail(analysisC);raise
if __name__=='__main__':run()