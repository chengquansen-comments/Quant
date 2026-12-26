"""JF34P: separately frozen probability-to-inventory experiment. No future-label filter on decisions."""
import sys
sys.setrecursionlimit(max(sys.getrecursionlimit(),5000))
from .z8_jf33_eligible import *
from . import z8_jf33_inputs as main33,z8_jf33_run as frozen33
inp=root.with_name('z8-jf34p-signals_20261226')
runpath=root.with_name('z8-jf34p_20261226')
checks=root.with_name('z8-jf34p-audit_20261226')
nativepath=root.with_name('z8-jf34p-native_20261226')
assessment=root.with_name('z8-jf34p-summary_20261226')
specs={f'Z8.JF34P-{tag}@0.1.0':v for tag,v in [('main',('flow',0,.05)),('lo',('flow',0,.02)),('hi',('flow',0,.10)),('rolling',('flow',504,.05)),('price',('price',0,.05)),('net',('net',0,.05))]}
new=list(specs);primary=[new[0]];focus=new[0];neighbors={focus:new[1:3]}
probe=controls+primary;allkeys=controls+new
paired={focus:focus.replace('@','-JV01@')};attr=list(paired.values())
failedp=inp
inp=root.with_name('z8-jf34p-signals-r2_20261226')
def run():
    write_frozen(failedp/'failed_run.json',dict(protocol=digest(failedp/'protocol.json'),error='逐特征对账查出主动量占比符号与已冻结模型不一致，已在产生交易之前中止。按原特征方向复算，并核对全部历史预测。'))
    inp.mkdir(exist_ok=True)
    p=read_json(main33.inp/'protocol.json')
    p.update(strategy_id='Z8.JF34P-r2',variants=specs,parameters=dict(primary=primary,focus=focus,neighbors=neighbors,paired=paired,events=groups(),conditions=cases34,limits=gate.LIMITS,
          family=207,trial_sensitivity=2808,split=982,
          overlay='原3期前21期下跌组。按JF33-R2中的强价格基准及净主动特征，扩展估计，前504期不变，隔一日每126期更新，标签仅在训练时排除跨段。仅对未满足新增差额，预测低于训练期止跌率时，推迟比例为0.5乘以1减预测值除训练率，范围0至50%，增减各限25点。超出条件逐步解除。第一笔按实际差额，无强卖或主动加杠杆。'),
       data_visibility=dict(failure=digest(failedp/'failed_run.json'),model=verified(real),origin=verified(main33.inp),base=verified(frozen33.runpath),code=digest(Path(__file__))),
       scoring='看到净主动特征的时序改善后追加。单独冻结，不改变原系列判决。比较原规则、纯价格及只加净主动量。完整组合双成本较低Calmar，z2-robustness@1.0.0及原大增量门槛不变。附加复核自504起，保留所有失败，独立前瞻0。')
    freeze(inp,p)
    ds,tapes=raw_inputs();s=signals(tapes,3,1.25,.5)
    a,m=make(ds,tapes,s,'bottom',10)
    t=a['t'];j=a['j'];y=a['y']
    live=[(coin,i)for coin,d in enumerate(s)for i in np.flatnonzero(d['downtrend']&d['eligible'])]
    J,T=np.array(live).T
    F=lambda key:np.array([s[u][key][i]for u,i in live])
    with np.load(prices.panel/'features.npz')as z:
        P=np.column_stack([z['21_5_'+k][J,T]for k in ['rebound','recent','momentum','draw','vol','rv','bias','E','de','moving']])
    price=np.column_stack([F('prior'),F('momentum'),F('last'),F('z'),F('rv'),abs(F('z')),P])
    x=-F('q');s0=F('flow');last=-F('old')
    flow=np.column_stack([price,x,s0,np.log(F('sell')),last])
    obj={'price':price,'flow':flow,'net':np.column_stack([price,x,s0,last])}
    rid={q:i for i,q in enumerate(live)};ii=np.array([rid[v]for v in zip(j,t)])
    np.testing.assert_allclose(flow[ii,:6],m['price'])
    np.testing.assert_allclose(flow[ii,-4:],m['flow'][:,6:10])
    ref=data(real,'predictions');series={};track=[];clock=[]
    for name,(mode,train,pen)in specs.items():
        d=obj[mode];assert np.isfinite(d).all()
        ratio=np.zeros((len(ds),4));prob=np.full(len(t),np.nan)
        for k in range(504,len(ds),126):
            sel=(t+10<k)&(t>=max(0,k-10-train)if train else t>=0)
            live0=(T>=k)&(T<k+126);w=ml.balance(t[sel]);w/=w.sum()
            f=d[ii[sel]];mean=w@f;scale=np.sqrt(w@((f-mean)**2));scale[scale<1.e-9]=1.
            f=(f-mean)/scale
            base=w@y[sel];coef=np.linalg.solve((f.T*w)@f+np.eye(f.shape[1])*pen,f.T@(w*(y[sel]-base)))
            estimate=np.clip(base+((d[live0]-mean)/scale)@coef,0.,1.)
            a0=np.clip(.5*(1-estimate/base),0,.5)
            ratio[T[live0],J[live0]]=a0
            assert int(max(t[sel]))+10<k
            clock.append(dict(key=name,fit=ds[int(max(t[sel]))+10],start=ds[k],rate=base))
            if name==focus:
                track.extend(dict(asset=coins[u],day=ds[i],rate=base,predicted=p0,raw=r)for u,i,p0,r in zip(J[live0],T[live0],estimate,a0))
        current=np.zeros(4);a1=[]
        for r in ratio:
            current=current+np.clip(r-current,-.25,.25);a1.append(current.copy())
        series[name]=np.stack(a1)
    idx={(q['asset'],q['day']):q['predicted']for q in track}
    for q in ref:assert abs(idx[q['asset'],q['day']]-float(q['flow']))<1.e-10
    for c in cost:
        with np.load(main33.inp/(c+'.npz'))as z:
            indices=[int(k==up or k in attr)for k in allkeys+attr]
            d={name:z[name][indices]for name in z.files if name not in ('dates','keys')}
            for i,k in enumerate(allkeys+attr):
                if k not in controls:d['pending'][i]=series[focus if k in attr else k]
            store(inp/(c+'.npz'),dates=ds,keys=allkeys+attr,**d)
    rowsave(inp,'signals.csv',track);rowsave(inp,'folds.csv',clock)
    finish(inp,dict(count=len(track),forward=0));print(verified(inp))
if __name__=='__main__':run()
