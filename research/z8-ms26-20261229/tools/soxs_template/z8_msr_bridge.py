"""MS39. Common exposure and margin evidence; no selection or new signals."""
from .z8_msr_audit import *
G=H/'06-bridge'
def run():
    for p in (P,A,E):validate(p)
    lock(G,'39-account',[P,A,E,h.K],dict(plan='对齐MS02、MS01、R、JLR96与受检版本七种执行路径。计算新增压力日及去重、同日第三仓未退出额、保留原核心审批与现金口径、2026年4月至7月和其他时期。仅作解释和风险检查。'),names|baseline)
    flow=[];energy=[];loss=[];items=[]
    for cost in COST:
        for scene in scenes:
            def calc(k):
                if k in ['D','A']:return book.original(cost,'01'if k=='A'else'02',scene)
                if k in ('R','JLR96'):return eng.anchored(cost,'R'if k=='R'else'B',scene)
                return eng.load(P/f'late-{cost}-{k}.npz'if scene=='normal'else E/f'{scene}-{cost}-{k}.npz')
            paths={k:calc(k)for k in [*refs,*targets()]}
            table={k:pressure28(x,1.3,.45,.15)for k,x in paths.items()}if scene!='native'else {}
            for k,x in paths.items():
                data=dict(cost=cost,key=k,case=scene)
                if scene!='native':
                    ac,up=table[k];u=water(x)
                    for i in np.flatnonzero((ac>=1)|(up>=1)):
                        loss.append(dict(**data,decision=dates[i+CUT],settled=dates[i+CUT+1],impact=ac[i],bound=up[i],hit=int(ac[i]>=1),
                             old=u[i,0],needed=u[i,1],repaid=u[i,5],priorOutstanding=x['inv'][i,4]))
                    for label,l in [('original',0),('dual',0),('post',LAUNCH-CUT)]:
                        r=LAUNCH-CUT if label=='dual'else 1300
                        ix=slice(l,r)
                        coverage=sum(u[ix,5])/sum(u[ix,1])
                        flow.append(dict(**data,phase=label,n=r-l,coverage=coverage,deficit=sum(u[ix,1]-u[ix,5]),stress=max(ac[ix]),hits=sum(ac[ix]>=1),envelope=sum(up[ix]>=1),
                            missingLegacy=sum(x['inv'][ix,4]>1.e-6),avgLegacy=x['inv'][ix,4].mean()))
                for b in refs:
                    if k==b:continue
                    y=paths[b]
                    added=avoid=overAdd=overAvoid=''
                    if table:
                        q,p=table[b];a0,r=table[k];plus=lambda j,m:int(sum((j>=1)&(m<1)))
                        added=plus(a0,q);avoid=plus(q,a0);overAdd=plus(r,p);overAvoid=plus(p,r)
                    items.append(dict(**data,ref=b,added=added,avoided=avoid,addUpper=overAdd,avoidUpper=overAvoid,**a.stressrow(x,y,scene)))
        for k in [*targets(),'D','27','28','30','31','32']:
            x=get(cost,k);y=get(cost,'D')
            for label,l,r in [('spring',1238,1301),('earlier',0,1238),('later',1301,N),('original',CUT,N),('full',0,N),('pre',0,LAUNCH),('post',LAUNCH,N)]:
                gain=old.series(x)[l:r]-old.series(y)[l:r]
                net=(x['rows'][l:r,:3]-y['rows'][l:r,:3])*S
                ix=int(np.argmax(gain));miss=int(np.argmin(gain))
                money=x['rows'][l:r,:2].sum(1);other=y['rows'][l:r,:2].sum(1)
                energy.append(dict(key=k,cost=cost,period=label,start=dates[l],end=dates[r],crypto=sum(net[:,0]),v7=sum(net[:,1]),third=sum(net[:,2]),net=net.sum(),
                    peakDate=dates[l+ix+1],peakLog=gain[ix],worstDate=dates[l+miss+1],worstLog=gain[miss],terminal=np.expm1(gain.sum()),
                    frozenThirdCash=np.expm1(sum(np.log1p(money)-np.log1p(other))),withoutPeak=np.expm1(gain.sum()-gain[ix])))
    for name,d in [('account',items),('riskDates',loss),('funding',flow),('separate',energy)]:tab(G/(name+'.csv'),d)
    done(G,rows=len(items))
if __name__=='__main__':
    try:run()
    except Exception as e:fail(G,e);raise
