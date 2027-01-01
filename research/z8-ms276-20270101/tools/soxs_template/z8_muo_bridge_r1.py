"""Post-hoc support bound, not eligible for selection. Extends only the pilot cap."""
from .z8_muo_fit import *
bridgeC=home/'11b-bridge'
bridgeID='Z8.MS268B-pilot@0.1.0'
def worker(job):
    c,md=job
    lev=scale(c,F,md);oldRequest=rule.request
    def allow(k,row,cash,cap,fixed,prior,peak):
        if k==H and row[0]==1 and 1<=row[3]<=5 and peak<=1.e-10:
            return 0.,0.,min(cap*(6.-row[3])/5.*row[8],prior)
        return oldRequest(k,row,cash,cap,fixed,prior,peak)
    with patch.object(rule,'request',allow):
        x,m=sim(c,H,lev)
    base=book(c,F,md)
    y=x['stage'];f=y[:,12]>1e-10
    assert np.max(y[1:,12]-y[:-1,10])<1.e-9
    n=int(sum(f))
    j.checks.invariant(x)
    _,p,h=j.checks.stress(x,m)
    z.store(fp(bridgeC,c,'268B',md),nav=x['nav'],cal=x['cal'],turn=x['turn'],rows=x['rows'],stage=y,pressure=p,heavy=h)
    previous=load(fp(home/'11-bridge',c,'268B',md))
    for name,v0 in previous.items():
        check={'pressure':p,'heavy':h}.get(name,x.get(name))
        np.testing.assert_array_equal(v0,check)
    rows=[]
    for ph in ['actual','dual','post','late']:
        l,r=phases[ph];sl=slice(l-cut,r-cut)
        rows.append(dict(key='268B',cost=c,mode=md,phase=ph,scale=lev,steps=sum(f[sl]),episodes=len(set(y[sl][f[sl],0])),avg=y[sl,12].mean(),volgap=vol(x,cut)/targetVol(c)-1.,pressurePeak=max(p[sl]),**a.metric(x,base,l,r)))
    print('pilot-bridge',c,md,n,flush=True)
    return rows
def run():
    if sealed(bridgeC):return
    assert sealed(fitC)
    freeze(bridgeC,[planC,fitC,*stages],dict(variant=bridgeID,fix='原11-bridge已产出四条路径，汇总的压力峰值与高水位日期同名。仅区分列名后按原策略复跑并与中断前的数组核对。',postHoc=True,selection=False,reason='在主窗原倍率两档均见268F没有延续。保留原结果，单独诊断放宽为只延续紧邻转折前一日已同意的首档，仍要通过原有审批。最多1.25点，不需要末日二档。若前一天二档为零，扩张期首五期按100%至20%乘自修复起点以来价格涨幅保留率及原首档上限，每日不超过上一期。配对使用267C尺度，不独立选倍率。记入累计试验，不参评。'))
    try:
        rows=sum(serial(worker,[(c,md)for c in costs for md in modes]),[])
        csvout(bridgeC,'bridge',rows);end(bridgeC,version=bridgeID,eligible=False)
    except Exception:fail(bridgeC);raise
if __name__=='__main__':run()
