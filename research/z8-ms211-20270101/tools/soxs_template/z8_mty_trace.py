"""Post-hoc accounting. No output used by strategy, selection or risk matching."""
from .z8_mty_fit import *
diag=home/'11-flow'
links={'203X':'201X','203R':'200R','204F':'201P'}
def run():
    if sealed(diag):return
    assert sealed(matched)
    freeze(diag,[matched,lastStudy.metrics,*stages],dict(links=links,horizons=[1,5,20],use='解释性诊断。申请、批准目标、模拟持仓和现金分列。以同日正式版为参照比较审批目标和期末模拟持有的变化方向，不能当订单成交率。只对区间内且有完整后续收盘的转配看接收与出让篮子的后续价格差，按每次转配金额加权，未计费，观察重叠，不纳入选型。'))
    try:
        summary=[];detail=[];pairs=[];events=[]
        for c in costs:
            b=path(c,B)
            for k in active:
                x=path(c,k);f=x['allocationX']
                w=f[:,:,1]-f[:,:,0]
                cash=np.maximum(w,0.).sum(1)
                assert np.max(abs(w.sum(1)))<1.e-12
                same=lambda col:x[col][:,1:4]-b[col][:,1:4]
                signal=(same('goal')*w).sum(1)>1.e-14
                held=(same('core')*w).sum(1)>1.e-14
                prices=f[:,:,15]
                idx=np.flatnonzero(cash>1.e-10)
                for i in idx:
                    s=dict(cost=c,key=k,day=dates[i+cut],amount=cash[i]*S,goalAligned=signal[i],heldAligned=held[i])
                    for j0,asset in enumerate(('ETH','SOL','HYPE')):
                        for label,vec in [('ask',w),('target',same('goal')),('inventory',same('core'))]:
                            s[label+asset]=vec[i,j0]*S
                    detail.append(s)
                for ph in ['actual','dual','late','post','native94']:
                    l,r=phases[ph];u,v=l-cut,r-cut
                    part=idx[(idx>=u)&(idx<v)]
                    tags=dict(key=k,phase=ph,cost=c)
                    delta=(x['rows'][l:r,:3]-b['rows'][l:r,:3]).sum(0)*S
                    rel=lambda a0:a0['nav'][r]/a0['nav'][l]/(b['nav'][r]/b['nav'][l])-1.
                    summary.append(dict(**tags,count=len(part),clusters=int(len(part)>0)+sum(np.diff(part)>21),amount=cash[part].sum()*S,approved=sum(signal[part]),inventory=sum(held[part]),crypto=delta[0],semi=delta[1],third=delta[2],net=sum(delta),relative=rel(x),totalError=max(abs(w[u:v].sum(1)))))
                    if k in links:
                        prior0=lastStudy.path(c,links[k])
                        pairs.append(dict(**tags,previous=links[k],prior=rel(prior0),current=rel(x),change=(1.+rel(x))/(1.+rel(prior0))-1.))
                    for horizon in (1,5,20):
                        ix=part[(part+horizon<=v)&(part+horizon<len(prices))]
                        spread=((prices[ix+horizon]/prices[ix]-1.)*w[ix]).sum(1)/cash[ix]
                        events.append(dict(**tags,periods=horizon,n=len(ix),wins=sum(spread>0),mean=np.mean(spread)if len(ix)else '',median=np.median(spread)if len(ix)else '',weighted=np.average(spread,weights=cash[ix])if len(ix)else ''))
        for name,rows in [('totals',summary),('details',detail),('pairs',pairs),('outcomes',events)]:csvout(diag,name,rows)
        end(diag,diagnostic=True)
    except Exception:fail(diag);raise
if __name__=='__main__':run()