"""J32 + J33. Measured exposure and trend state, always before the labelled return."""
from .z8_j30_robust import *
from . import z8_j30_robust as j30,z8_j31_analysis as j31,z8_j01_official as registration
from functools import lru_cache
from datetime import timedelta
failed32=root.with_name('z8-j32-33_20261225')
out=root.with_name('z8-j32-33-r2_20261225')
spans=[('all',0,1300),('pre',0,982),('post',982,1300)]
size=75000
@lru_cache(None)
def panel0():
    ds,p,hashes=old24.feeds()
    raw=old24.panel()
    # Industry proxies only determine signal, no future bars.
    k=np.log1p(np.nan_to_num(raw,nan=0.))
    return ds,np.column_stack([k,np.diff(np.log(p),axis=0)]),hashes
def indicators(X,n):
    # Each row uses only the last n completed periods, starting before today's close.
    s=np.vstack([np.zeros(X.shape[1]),np.cumsum(X,axis=0)])
    v=np.vstack([np.zeros(X.shape[1]),np.cumsum(X**2,axis=0)])
    a=np.maximum(0,np.arange(len(s))-n)
    return (s-s[a])/np.sqrt((v-v[a]).clip(1.e-16))
def sample(c,idx):
    ds,X,_=panel0();z=books(idx,size,c,j1)
    book=z['book'];held=z['hold']
    w=readw(home,c,'dyn25')[:-1]
    target=w*(1-book[:,4:5]/size)*np.repeat(book[:,[24,23]],[4,3],axis=1)
    np.testing.assert_allclose(target[1:,:4]*held[1:,:,12]/held[:-1,:,12],held[1:,:,1]/size,atol=1.e-9)
    prev=np.vstack([target[0],np.c_[held[:-1,:,0]/size,target[:-1,4:]]])
    p=np.maximum(abs(target),abs(prev))
    risk=du.settled.g.stress(p*np.sign(-du.settled.g.SEVERE),du.settled.g.SEVERE,size,du.settled.TABLE)
    add=(p-abs(prev)).sum(1);both=(target[:,4]<0)&(target[:,5]>0)
    trend=indicators(X,21)[:-1];fast=indicators(X,5)[:-1]
    def bar(v):
        return np.c_[v[:,:4],v[:,4:].mean(1)]
    masses=np.c_[abs(target[:,:4]),abs(target[:,4:]).sum(1)]
    def avg(v):return np.sum(masses*bar(v),axis=1)/masses.sum(1).clip(1.e-10)
    weak=(avg(trend)<0)&(avg(fast)<0)
    flow=book[:,0]/size
    return dict(risk=risk,add=add,both=both,trend=avg(trend),fast=avg(fast),weak=weak,boost=np.maximum(book[:,23],book[:,24])>1+1.e-9,ret=flow,crypto=book[:,1]/size,v7=book[:,2]/size,target=target,previous=prev)
def run():
    write_frozen(failed32/'failed_run.json',dict(strategy_id='Z8.J32-J33-scan',protocol_sha256=digest(failed32/'protocol.json'),error='原库存表的目标按下一估值价格标记，和决策时目标不一致，断言中止。改按决策权重与当期预留及倍率复原，下一价格只验证，不用于决策。'))
    out.mkdir(exist_ok=True)
    assert registration.configuration()['strategy']==j1
    ds,X,h=panel0();idx=inputs()
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J32-J33-scan-r2',capital=size,controls=[j1],variants=['Z8.J32-trend@0.1.0','Z8.J33-expansion@0.1.0'],parameters=dict(windows=[5,21],anchors=[.35,.425,.50,.65,.85],events=groups()),
        scoring='只做历史归因，不产生交易。检验强趋势增加风险能否获得正向漂移，压力叠加且趋势转弱是否增加下一期亏损。先看连续段及年度分布，再决定是否建模。用下一期已实现收益作标签，不作为当日输入。观察触发、尾损及上涨成本，组别可以重叠。',data_visibility=dict(failed=digest(failed32/'failed_run.json'),code=digest(Path(__file__)),inputs={q.name:verified(q) for q in [root,review,report]},prices=h))
    freeze(out,p)
    rr=[];daily=[];support=[]
    for c in cost:
        v=sample(c,idx);N=len(ds)-1
        assert X.shape==(N,6)
        for n in (5,21):np.testing.assert_array_equal(indicators(X[:982],n),indicators(X,n)[:983])
        for i in range(N):
            daily.append(dict(cost=c,day=ds[i],end=ds[i+1],**{k:u[i] for k,u in v.items() if u.ndim==1}))
        for ph,l,r in spans:
            base=(np.arange(N)>=max(21,l))&(np.arange(N)<r)
            for t in [.35,.425,.50,.65,.85]:
                for positive in [True,False]:
                    m=base&((v['risk']>t)==positive);a=np.flatnonzero(m)
                    support.append(dict(cost=c,phase=ph,t=t,above=positive,n=len(a),runs=int(sum(np.diff(np.r_[-2,a])>1)),years=dict(Counter(ds[i][:4]for i in a))))
            high=v['risk']>.425;exp=v['add']>1.e-9;soft=v['weak']
            for label,mask in [('all',base),('rise',exp),('double',v['both']&v['boost']),('both_only',v['both']&~v['boost']),('high',high),('high_rise',high&exp),('high_weak',high&soft),('high_other',high&~soft),('high_slow_negative',high&(v['trend']<0)),('high_fast_negative',high&(v['fast']<0))]:
                ids=np.flatnonzero(base&mask);gain=v['ret'][ids]
                rec=dict(cost=c,phase=ph,tag=label,n=len(ids),runs=int(sum(np.diff(np.r_[-2,ids])>1)),years=dict(Counter(ds[i][:4]for i in ids)))
                if len(ids):
                    rec.update(mean=gain.mean(),win=np.mean(gain>0),tail=np.sort(gain)[:int(np.ceil(len(gain)*.05))].mean(),worst=min(gain),log=np.log1p(gain).sum(),
                       loss=-gain.clip(max=0).sum(),profit=gain.clip(min=0).sum(),risk=v['risk'][ids].mean(),ex5=sum(gain<-.05))
                rr.append(rec)
    for fn,q in [('daily',daily),('support',support),('scan',rr)]:rowsave(out,fn+'.csv',q)
    finish(out,dict(rows=len(daily),forward=0));print(verified(out))
if __name__=='__main__':run()
