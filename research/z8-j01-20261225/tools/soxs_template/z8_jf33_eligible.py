"""JF33-R2: challenge order-flow lift with known support distance and actual buy needs."""
import sys
sys.setrecursionlimit(max(sys.getrecursionlimit(),5000))
from .z8_jf33_lift_r2 import *
from . import z8_jf33_run as live33
real=root.with_name('z8-jf33-eligible_20261226')
def run():
    real.mkdir(exist_ok=True)
    p=read_json(lift/'protocol.json')
    p.update(strategy_id='Z8.JF33-eligibility',variants={'Z8.JF33-R2@0.1.0':'更强价格对照与实际新增需求'},
        scoring='已见结果后的反证。原3日段之前21期下跌全部样本，预测未来10期守住最近6根低点且终点更高。给价格对照增加距锚点幅度、近5日反弹和价格效率等。仅在评价时根据同日J01实际模拟待买差额筛选，不改变训练集，不作新交易。扩展和504期、资产剔除、63和126期分块。',data_visibility=dict(parent=verified(lift),ledger=verified(runpath),script=digest(Path(__file__))))
    freeze(real,p)
    ds,tapes=raw_inputs();s=signals(tapes,3,1.25,.5)
    a,m=make(ds,tapes,s,'bottom',10)
    t=a['t'];j=a['j']
    with np.load(prices.panel/'features.npz')as z:
        col=lambda name:z['21_5_'+name][j,t]
        P=np.column_stack([col(n)for n in ['rebound','recent','momentum','draw','vol','rv','bias','E','de','moving']])
    assert np.isfinite(P).all()
    extended=np.column_stack([m['price'],P]);parts=m['flow'][:,6:10]
    pack=dict(price=extended,net=np.column_stack([extended,parts[:,[0,1,3]]]),flow=np.column_stack([extended,parts]),response=np.column_stack([extended,m['response'][:,6:]]))
    idx={(q['cost'],q['key']):i for i,q in enumerate(data(runpath,'metrics'))if q['scenario']=='normal'}
    with np.load(runpath/'paths.npz')as z:actions=z['actions']
    records=[];daily=[];intervals=[];rng=np.random.default_rng(333802)
    for omit in ['all',*coins]:
        subset=(j>=0)if omit=='all'else(j!=coins.index(omit))
        u={k:v[subset]for k,v in a.items()};T=u['t'];J=u['j']
        for n in ([0,504]if omit=='all'else [0]):
            pred,_=ml.predict(u,{k:v[subset] for k,v in pack.items()},10,n,.05,list(pack))
            masks={'all':T>=0,'first':u['first']}
            for c in cost:
                for k in [j1,up]:masks[('J01'if k==j1 else 'JV01')+'-'+c]=actions[idx[c,k],T,J,3]>1.e-6
            for ph,l,h in spans:
                for case,sub in masks.items():
                    valid=sub&(T>=max(l,504))&(T+10<=h)
                    if omit!='all'and(case!='all'or ph!='all'):continue
                    if not valid.any():continue
                    for method in ['net','flow','response']:
                        q=prev32.diff(u,pred,'price',method,valid)
                        records.append(dict(phase=ph,test=case,train=n,omit=omit,model=method,**q))
                        if method=='flow'and omit=='all'and not n and case in ['all','J01-main','first']:
                            b=prev32.calendar(u,pred,'price',method,valid,len(ds))[max(l,504):h-9]
                            for block in [63,126]:
                                intervals.append(dict(phase=ph,test=case,block=block,**prev32.uncertainty(b,block,rng)))
            if omit=='all' and not n:
                for i in np.flatnonzero(T>=504):
                    daily.append(dict(day=ds[T[i]],asset=coins[J[i]],end=ds[T[i]+10],label=u['y'][i],buy=int(masks['J01-main'][i]),**{k:v[i]for k,v in pred.items()}))
    for n,r in [('results',records),('predictions',daily),('intervals',intervals)]:rowsave(real,n+'.csv',r)
    finish(real,dict(count=len(daily),forward=0));print(verified(real))
if __name__=='__main__':run()
