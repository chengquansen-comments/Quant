"""Frozen follow-up placebo after the raw screen. No reselection."""
from .z8_mtz_fit import *
fixed=home/'12-fixed'
subjects=['207F','208B','208D','209G','210L','210S']
codes0={k:'Z8.MS'+k+'-flat@0.1.0'for k in subjects}
def run():
    if sealed(fixed):return
    assert all(sealed(p)for p in stages)
    factors={}
    for c in costs:
        factors[c]={}
        for k in subjects:
            f=path(c,k)['allocationX'][:train-cut]
            factors[c][k]=float(np.sum(f[:,:,4])/np.sum(f[:,:,0]))
    freeze(fixed,[*stages,plan],dict(ids=codes0,scale=factors,scope='看过原倍率的总额调整结果后追加的反事实。将每个方案开发813期三币原申请加权平均倍率固定到全段，无周期时序与内部转配。BTC、总账审批和成交模拟不变。逐成本各校准一次，只用开发期，披露开发与后段偏差。仅作诊断，不纳入选型与晋升。'))
    try:
        rows=[];cross=[]
        for c in costs:
            b=path(c,B)
            for k in subjects:
                x=path(c,k);fac=factors[c][k]
                def flat(code,req,*args,**kwargs):
                    assert code==k
                    gamma=np.where(req>0,fac-1.,0.)
                    g=req*(1+gamma)
                    trace=np.zeros((len(req),10))
                    trace[:,0]=req;trace[:,1]=g;trace[:,3]=gamma;trace[:,4]=g
                    return g,gamma,np.zeros_like(req),trace
                with patch.object(policy,'step',flat):
                    y,m=sim(c,k,minute=True)
                fp0=fp(fixed,c,k+'-flat')
                z.store(fp0,**{q:y[q]for q in ['nav','cal','goal','core','rows','allocationX','rights','order']})
                j.checks.invariant(y)
                pres=[]
                for key,v,m0 in [(k,x,path(c,k,True)),(k+'-flat',y,m)]:
                    _,p0,h0=j.checks.stress(v,m0);pres.append(p0)
                    for i in np.unique(np.r_[np.flatnonzero(p0>=1),p0.argmax()]):
                        cross.append(dict(key=key,cost=c,day=dates[cut+i],peak=p0[i],held=m0['peak_equity'][i],pending=m0['peak_pending'][i],buy=m0['peak_buy_first'][i],tie=m0['peak_tie_first'][i],budget=sum(v['allocationX'][i,:,4]),before=sum(v['allocationX'][i,:,0])))
                for ph in ['actual','earlyClean','dual','post','late','native94']:
                    l,r=phases[ph];s0=slice(l-cut,r-cut)
                    mean=lambda t:t['allocationX'][s0,:,4].sum(1).mean()
                    ax=a.metric(x,b,l,r);ay=a.metric(y,b,l,r)
                    term=lambda v:v['nav'][r]/v['nav'][l]
                    rows.append(dict(cost=c,key=k,phase=ph,level=fac,avgDyn=mean(x),avgFlat=mean(y),nominalDyn=x['rows'][l:r,4].mean(),nominalFlat=y['rows'][l:r,4].mean(),dynamic=term(x)/term(b)-1.,constant=term(y)/term(b)-1.,vsFlat=term(x)/term(y)-1.,cm= ax['calmar']-ay['calmar'],dd=ax['dd']-ay['dd'],peak=max(pres[0][s0]),peakFlat=max(pres[1][s0])))
                print(c,k,'flat',fac,flush=True)
        csvout(fixed,'compare',rows);csvout(fixed,'peaks',cross);end(fixed,ids=codes0)
    except Exception:fail(fixed);raise
if __name__=='__main__':run()