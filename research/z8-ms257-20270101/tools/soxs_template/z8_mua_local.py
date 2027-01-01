"""Attribution only. Fix the matched formal core scale and adjust only approved alt requests."""
from .z8_mua_fit import *
local=home/'12-local'
tests0=['211U','213P']
versions={k:'Z8.MS'+k+'-altMatch@0.1.0'for k in tests0}
def replay(c,k,alpha):
    native=policy.calculate
    def shrink(key,req,*args,**kwargs):
        assert key==k
        v=req.copy();v[1:-3]*=alpha
        return native(key,v,*args,**kwargs)
    with patch.object(policy,'calculate',shrink):
        return sim(c,k,scale(c,B,'risk'),minute=True)
def run():
    if sealed(local):return
    assert sealed(matched)
    freeze(local,[plan,matched,*stages],dict(status='事后对照，不参与原排名。已见主窗及分段归因，检查压低半导体基础申请对加密研究的影响。比较只截超限的增强和保留行业空间的联合审批。已知MS211U原倍率双正而等风险转负。',ids=versions,
     calibration='以正式版各成本配平的双核基础倍率不动，BTC原轮换不动，只对同类成分币当次正申请统一缩放。仍过同一风控与整本订单模拟。以同成本配平正式版前813个净收益期波动为目标，不看收益选倍率，候选在0.75到1之间。首次用开发期原倍率累计基础额除以累计动态申请，第二次取1或0.88，后按前两次误差割线插值，斜率约束0.15到2，最多四次，误差0.24%时可早停。对配平正式和210S最大误差0.5%。另记后段风险、实际行业敞口及常规1.3倍冲击。独立记录，不替代正式口径。'))
    try:
        rows=[];attempts=[]
        for c in costs:
            b=book(c,B);target=vol(b,cut)
            for k in tests0:
                x=path(c,k);f=x['allocationX'][:train-cut]
                alpha=float(np.clip(f[:,:,0].sum()/f[:,:,4].sum(),.75,1.))
                trail=[];best=None
                for i in range(4):
                    if i==1:alpha=1. if trail[-1][1]<0. else .88
                    if i>=2:
                        u,g=trail[-2];v,h0=trail[-1]
                        slope=max(.15,min(2.,(h0-g)/(v-u)))
                        alpha=float(np.clip(v-h0/slope,.75,1.))
                    if any(abs(alpha-u)<1.e-8 for u,_ in trail):break
                    y,m=replay(c,k,alpha)
                    err=vol(y,cut)/target-1.
                    trail.append((alpha,err))
                    z.store(fp(local,c,k+'-trial'+str(i)),nav=y['nav'],cal=y['cal'])
                    attempts.append(dict(key=k,cost=c,trial=i,level=alpha,error=err,goal=target))
                    if best is None or abs(err)<best[0]:best=abs(err),i,alpha,y,m
                    if abs(err)<.0024:break
                _,i,alpha,y,m=best
                j.checks.invariant(y)
                _,peak,heavy=j.checks.stress(y,m)
                storex(local,c,k,y,m)
                fit=max(abs(vol(y,cut)/vol(book(c,q),cut)-1.)for q in (B,D))
                for ph in ['actual','earlyClean','dual','late','post','native94']:
                    l,r=phases[ph];sl=slice(l-cut,r-cut)
                    m0=a.metric(y,b,l,r);base=a.metric(b,b,l,r)
                    delta=(y['rows'][l:r,:3]-b['rows'][l:r,:3]).sum(0)*S
                    rows.append(dict(key=k,cost=c,phase=ph,trial=i,level=alpha,core=scale(c,B),match=fit<=.005,gap=vol(y,cut)/target-1.,maxGap=fit,relative=m0['relative'],dd=m0['dd'],ddDelta=m0['dd']-base['dd'],cm=m0['calmar'],cmDelta=m0['calmar']-base['calmar'],cagr=m0['cagr'],crypto=delta[0],semi=delta[1],third=delta[2],semiAvg=y['rows'][l:r,5].mean(),refSemi=b['rows'][l:r,5].mean(),vol=vol(y,l,r),volRef=vol(b,l,r),peak=max(peak[sl]),hits=sum(peak[sl]>=1.),heavy=sum(heavy[sl]>=1.)))
                print(c,k,alpha,fit,flush=True)
        csvout(local,'trials',attempts);csvout(local,'attribution',rows);end(local,ids=versions)
    except Exception:fail(local);raise
if __name__=='__main__':run()