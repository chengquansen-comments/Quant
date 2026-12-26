"""WX02. Independent market clock and ex-ante 21-close opportunity/risk estimates."""
from .z8_wx01_ledger import *
from . import z8_jf29_forces_r2 as tape29,z8_j38_cycles as m38
periods=[(21,63),(5,21),(42,126)]
stages=['修复','扩张','转弱','收缩']
states=['上低下低','上高下低','上低下高','上高下高']
def mean(v,n):
    return np.r_[np.full(n-1,np.nan),np.lib.stride_tricks.sliding_window_view(v,n).mean(1)]
def phase(v,f,s):
    p=np.exp(v-v[0]);fast=mean(p,f);slow=mean(p,s)
    return np.where(p>fast,np.where(fast>slow,1,0),np.where(fast>slow,2,3)),p>fast
def market():
    ds,tapes,_=m38.clocks()
    days,x,at=tapes[0,'D'];ed,y,iy=tapes[1,'D']
    ny=m38.du.u.official.x.PH.F.schedule('2020-10-05',ds[-1])
    vis=[d if ny[d][1]>=m38.du.u.official.x.r.closes(d)else str(date.fromisoformat(d)-timedelta(days=1))for d in ed]
    loc=np.searchsorted(days,vis,side='right')-1
    start=len(y)-len(ds)
    assert start>126 and np.array_equal(loc[start:],at) and ed[start:].tolist()==ds
    y=y[1:];x=x[loc[1:]];start-=1
    assert min(loc[1:])>=0
    return ds,np.stack([x,y,(x+y)/2]),start
def opportunities(v,start):
    x,y,z=v
    W=np.lib.stride_tricks.sliding_window_view(z,63)[start-62:]
    M=np.lib.stride_tricks.sliding_window_view(np.diff(z),21)[start-21:]
    return np.column_stack([W.max(1)-W[:,-1],W[:,-1]-W.min(1),M.sum(1),M.std(1,ddof=1),
        (x-y)[start:]-(x-y)[start-21:-21]])
def potential(x,z,t,k):
    # End of every analog is strictly before the signal.
    a=x[:t-21];dist=np.sum(((a-x[t])/np.maximum(a.std(0),1.e-10))**2,axis=1)
    valid=np.ones(len(a),bool);idx=[]
    for i in np.argsort(dist,kind='stable'):
        if not valid[i]:continue
        idx.append(int(i));valid[max(0,i-20):i+21]=False
        if len(idx)==k:break
    if len(idx)<k:return None
    archive=np.lib.stride_tricks.sliding_window_view(z[:t],22)
    path=np.expm1(archive-archive[:,:1])
    values=np.c_[path.max(1),-path.min(1),path[:,-1],path[:,-1]>0]
    q=values[idx].mean(0);base=values.mean(0)
    assert max(idx)+21<t and min(np.diff(sorted(idx)))>=21
    return idx,q,base,int(q[0]>base[0])+2*int(q[1]>base[1])
def liquidity(ds):
    # Public flow observable at the signal. Actual book depth is not in the archive.
    days={s:[]for s in coins}
    for row in data(tape29.panel,'volume'):days[row['asset']].append((row['day'],float(row['approx'])))
    with np.load(f21.study/'inputs.npz')as a:
        assert a['dates'].tolist()==ds;cut=a['cut']
    arr=np.full((len(ds),4),np.nan)
    for j,s in enumerate(coins):
        d,v=zip(*days[s]);m=mean(v,21)
        i=np.searchsorted(d,cut[j],side='right')-1
        for t in np.flatnonzero(i>=21):
            assert d[i[t]]<=ds[t]
            arr[t,j]=v[i[t]]/m[i[t]-1]
    assert np.isnan(arr[:982,3]).all()
    return arr
def run():
    study.mkdir(exist_ok=True)
    p=read_json(folder/'protocol.json')
    p.update(strategy_id='Z8.WX02-potentials',data_visibility=dict(parent=digest(folder/'protocol.json'),price=digest(st.diagnostic.prices),signals=verified(f21.study),tape=verified(tape29.panel),code=digest(Path(__file__))),
       scoring='事前状态、事后结果分列。双核心等权几何合成价格用于划分共同环境，不能解释为账户收益。训练截止前一共同日。相似历史只用于解释，不切换策略。若上高组未来最大上涨或下高组未来最大下跌没有在两时期同向分离，禁止作为择时条件。')
    freeze(study,p)
    ds,v,start=market();z=v[2,start:];x=opportunities(v,start)
    for i in (700,982,1201):np.testing.assert_allclose(x[:i],opportunities(v[:,:start+i],start))
    L=liquidity(ds);n=len(ds)
    signals=[];clock=[];entries=[];scores=[];models=[];matrix={};sample=[]
    for j,key in enumerate(['crypto','semi','mix']):
        for f,s in periods:
            c,u=phase(v[j],f,s);phase0=c[start:];u0=u[start:]
            matrix[f'{key}{f}']=phase0
            ids=np.flatnonzero((phase0==0)&u0&~u[start-1:-1])
            last=-1
            for i in ids:
                if i<last or i+21>=n or i<982<i+21:continue
                last=i+21
                entries.append(dict(index=i,asset=key,fast=f,day=ds[i],last=ds[i+21],outcome=np.expm1(v[j,start+i+21]-v[j,start+i]),early=np.expm1(v[j,start+i+5]-v[j,start+i])))
    for t in range(n-1):
        clock.append(dict(day=ds[t],end=ds[t+1],phase='pre'if t<982 else 'post',market=z[t],change=np.expm1(z[t+1]-z[t]),**{k:stages[m[t]]for k,m in matrix.items()},
                 volume_ratio=np.nanmedian(L[t])if np.isfinite(L[t]).any()else None))
    for k in (8,12,16):
        arr=np.full(n,-1,int)
        for t in range(504,n-1):
            estimator=potential(x,z,t,k)
            if estimator is None:continue
            ids,q,b,state=estimator;arr[t]=state
            sample.append(dict(day=ds[t],k=k,through=ds[t-1],analogs=[ds[i]for i in ids]))
            row=dict(i=t,day=ds[t],k=k,phase='pre'if t<982 else 'post',cycle=stages[matrix['mix21'][t]],potential=states[state],state=state,
                upside=q[0],downside=q[1],mean=q[2],hit=q[3],base_up=b[0],base_down=b[1],valid=int(t+21<n and not t<982<t+21))
            if row['valid']:
                y=np.expm1(z[t:t+22]-z[t])
                row.update(max_up=max(y),max_down=-min(y),realized=y[-1],last=ds[t+21])
            signals.append(row)
        matrix['potential'+str(k)]=arr
        for ph,l,h in spans:
            eligible=[r for r in signals if r['k']==k and l<=r['i']<h and r['valid']]
            for axis,bit in [('up',1),('down',2)]:
                for high in (0,1):
                    r=[o for o in eligible if bool(o['state']&bit)==high];val=lambda label:float(np.mean([t[label]for t in r])) if r else None
                    scores.append(dict(phase=ph,k=k,axis=axis,high=high,days=len(r),estimated=val(axis+'side'),real=val('max_'+axis),ending=val('realized')))
                for key in ['model','mean']:
                    errors=[(t[axis+'side' if key=='model' else 'base_'+axis]-t['max_'+axis])**2 for t in eligible]
                    models.append(dict(phase=ph,k=k,axis=axis,mode=key,days=len(errors),mse=np.mean(errors)))
    for a,r in [('clock',clock),('repairs',entries),('potential',signals),('calibration',scores),('forecasts',models),('analogs',sample)]:rowsave(study,a+'.csv',r)
    store(study/'clock.npz',dates=ds,price=v[:,start:],features=x,volume=L,**matrix)
    finish(study,dict(days=n-1,forward=0));print(verified(study))
if __name__=='__main__':run()
