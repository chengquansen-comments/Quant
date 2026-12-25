"""Fixed J01 event attribution, re-identified candidate drawdowns, block sensitivity."""
from .z8_j24_segments import *
from .z8_j17_evidence import blocks
detail=root.with_name('z8-j22-25-events_20261225')
def run():
    detail.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J22-J25-events',data_visibility=dict(input=verified(root),segments=verified(seg),events=verified(event21.eventsdir),daily=verified(base21.out),script=digest(Path(__file__))),
     scoring='J21原始峰至谷、谷至首次收复、谷底后不超过三个共同收盘，分列原J01与各候选。自身回撤重找高点。额外诊断：15%事件下跌、恢复及其余区间分解相对对数收益，重抽共同日63/126期5000次，种子222425。评估分段信号覆盖和V7预算。仅历史，不选参。')
    freeze(detail,p)
    a=data(root,'metrics');z=dict(np.load(root/'paths.npz'));ds=z['dates'].tolist()
    d=dict(np.load(base21.out/'daily.npz'));dates=d['dates'].tolist();ix=d['ix']
    assert [dates[t]for t in ix]==ds
    ev=data(event21.eventsdir,'episodes')
    idx={(q['cost'],q['key']):i for i,q in enumerate(a)if q['scenario']=='normal'}
    res=[];summ=[];dd=[];bs=[];phase=[];changes=[];v7=[]
    for c in cost:
        ref=idx[c,j1];base=z['cal'][ref]
        np.testing.assert_array_equal(base,d['nav'][cost.index(c)])
        rows=[r for r in ev if r['scope']=='full' and r['cost']==c]
        for k in probe:
            i=idx[c,k];y=z['cal'][i]
            rel=np.diff(np.log(y/base));mask=np.zeros(len(rel))
            for e in rows:
                l,b,r=[dates.index(e[n])for n in ('peak','trough','end')]
                seen=[v for v in ix if b<v<=r];t=seen[2] if len(seen)>=3 else r
                if float(e['depth'])>15:
                    mask[l:b]=1;mask[b:r]=2
                g=lambda v,l,b:v[b]/v[l]-1
                loss=-g(y,l,b);back=g(y,b,r)
                res.append(dict(key=k,cost=c,id=e['id'],phase=e['phase'],peak=e['peak'],trough=e['trough'],end=e['end'],closed=e['recovered'],original=float(e['depth'])/100,loss=loss,saved=-g(base,l,b)-loss,
                    rebound=back,base_rebound=g(base,b,r),lost=g(base,b,r)-back,first3=g(y,b,t),base3=g(base,b,t),leg_log=rel[l:b].sum(),back_log=rel[b:r].sum(),relative=np.expm1(rel[l:r].sum())))
            for label,l,r in [('all',0,1300),('pre',0,982),('post',982,1300)]:
                lo,hi=ix[l],ix[r];v=y[lo:hi+1]
                m=1-v/np.maximum.accumulate(v);peaks=np.flatnonzero(m==0)
                trough=m.argmax();pt=v[:trough+1].argmax()
                depths=np.maximum.reduceat(m,peaks)
                dd.append(dict(cost=c,key=k,phase=label,peak=dates[lo+pt],low=dates[lo+trough],depth=max(m),**{'n'+str(h):sum(depths>h/100.)for h in (5,10,15,20)}))
                if k==j1:continue
                impact=[rel[lo:hi][mask[lo:hi]==j].sum()for j in [1,2,0]]
                assert abs(sum(impact)-np.log(y[hi]/y[lo]/(base[hi]/base[lo])))<1.e-10
                summ.append(dict(cost=c,key=k,phase=label,loss15_log=impact[0],recovery15_log=impact[1],other_log=impact[2],net_log=sum(impact),relative=np.expm1(sum(impact))))
                for n in (63,126):
                    d0=np.diff(np.log(z['nav'][i,l:r+1]/z['nav'][ref,l:r+1]))
                    v0=blocks(d0,n,np.random.default_rng(222425))
                    bs.append(dict(cost=c,key=k,phase=label,n=n,frequency=np.mean(v0>0),p05=np.quantile(v0,.05),p50=np.median(v0),p95=np.quantile(v0,.95)))
                rows0=[q for q in res if q['key']==k and q['cost']==c and (label=='all'or q['phase']==label)]
                for thr in [5,10,15,20]:
                    affected=[q for q in rows0 if q['original']>thr/100]
                    complete=[q for q in affected if q['closed']=='1']
                    phase.append(dict(key=k,cost=c,phase=label,threshold=thr,n=len(affected),closed=len(complete),saved=sum(q['saved']for q in affected),improved=sum(q['saved']>1.e-8 for q in affected),lost=sum(q['lost']for q in complete),lost3=sum(q['base3']-q['first3']for q in complete),back=sum(q['rebound']for q in complete),base_back=sum(q['base_rebound']for q in complete)))
                parts=z['legs'][i,l:r]/z['nav'][i,l:r,None];f0=z['legs'][ref,l:r]/z['nav'][ref,l:r,None]
                def logparts(m):
                    net=m.sum(1)
                    return (m*np.divide(np.log1p(net),net,out=np.ones_like(net),where=net!=0)[:,None]).sum(0)
                logs=logparts(parts)-logparts(f0)
                assert abs(logs.sum()-sum(impact))<1.e-9
                u=z['intent'][ref,l:r,2];w=z['intent'][i,l:r,2]
                changes.append(dict(cost=c,key=k,phase=label,crypto=logs[0],v7=logs[1],third=logs[2],sol_lower=sum(w<u-1.e-8),sol_mean=w.mean(),base_sol_mean=u.mean(),mean_cut=1-z['defense'][i,l:r].mean()))
    for key,values in [('events',res),('decomp',summ),('drawdowns',dd),('bootstrap',bs),('thresholds',phase),('sleeves',changes)]:rowsave(detail,key+'.csv',values)
    finish(detail,dict(events=len(res),forward=0));print(verified(detail))
if __name__=='__main__':run()
