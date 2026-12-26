"""WX18-B: build simultaneous functions on three independent market and accounting clocks."""
from .z8_wx18_sleeves_r2 import *
from . import z8_wx18_sleeves_r2 as funds
rolesdir=R/'z8-wx18-functions_20261226'
clocklag={'D':(5,21),'W':(1,4),'M':(1,3)}
def mean(v):return float(np.mean(v))if len(v)else None
def quant(v,x):return float(np.quantile(v,x))if len(v)else None
def delta(v):
    return np.r_[0.,np.cumsum(v)]
def prefix(v):return np.vstack([np.zeros((1,v.shape[1])),np.cumsum(v,axis=0)])
def grouped(rows,by):
    g=defaultdict(list)
    for r in rows:g[tuple(r[n]for n in by.split())].append(r)
    return g
def inputs(c):
    with np.load(panel/(c+'.npz'))as z:b=dict(z)
    a,v=wf.account(c)
    np.testing.assert_allclose(v,b['log'],atol=1.e-12)
    z=dict(np.load(cycle/'states.npz'));p=dict(np.load(panel/'third.npz'))
    assert np.array_equal(p['dates'],z['ds'])and np.array_equal(b['dates'],z['ds'])
    z.update(p)
    return z,a,b
def state(z,a,b,tf):
    markers=z['at'+tf];markers=markers[markers>=0];fast,slow=clocklag[tf]
    n=len(z['ds']);all0=np.full((n,3,5),-1,int)
    trace=np.full((n,3,7),np.nan);pos=np.full(n,-1,int)
    xs=prefix(b['log']);add=prefix(b['add']);cut=prefix(b['reduce']);inc=prefix(b['bids']);sell=prefix(b['exits'])
    relief=(b['reduce']-b['add']).clip(min=0)
    relief[:,2]=np.maximum(0.,a['trace'][:,5])
    net=prefix(relief);short=prefix((b['exits']-b['closed']).clip(min=0))
    for j in range(slow,len(markers)):
        t=markers[j];until=markers[j+1]if j+1<len(markers)else n
        t0=markers[j-1];t1=markers[j-fast];t2=markers[j-slow]
        # Only the last fully completed accounting periods are forward-held.
        flush=net[t]-net[t1];gap=short[t]-short[t0]
        grow=add[t]-add[t0]-cut[t]+cut[t0]
        recent=xs[t]-xs[t1]
        u=xs[t2:t+1]-xs[t2];mx=u.max(0);retained=np.divide(u[-1],mx,out=np.zeros(3),where=mx>1.e-10)
        trim=sell[t]-sell[t0]-inc[t]+inc[t0]
        flags=np.column_stack([(flush>1.e-5)&(gap<1.e-5),grow>1.e-5,recent>1.e-10,(mx>1.e-10)&(retained>=.5),trim>1.e-5])
        all0[t:until]=flags
        trace[t:until]=np.column_stack([flush,gap,grow,recent,mx,retained,trim])
        pos[t:until]=t
    assert np.all(pos<=np.arange(n))
    return all0,trace,pos
def market(z,n,tf,k=2.):
    key=['crypto','semi','third','four','three'][n]
    return z[key+tf+str(k)][:,0].astype(int)
def pathmarket(z,n):return z[['crypto','semi','third','four','three'][n]+'D']
def streams(c,z,a,b):
    values=prefix(b['log'])
    weights=np.c_[a['book'][:,6],a['book'][:,7],a['book'][:,5]]/size
    shape=len(values)
    return dict(gross=np.vstack([np.zeros(3),weights]),power=values,net=prefix(b['add']-b['reduce']),capital=np.vstack([np.zeros(3),b['budget']]),
          pressure=np.r_[0.,a['book'][:,22]],reserved=np.r_[0.,a['trace'][:,1]],room=np.r_[0.,a['trace'][:,0]],
          confirmed=np.r_[0.,a['trace'][:,5]],release=np.r_[0.,(a['trace'][:,2]-a['trace'][:,3]).clip(min=0)*size],
          market=np.column_stack([pathmarket(z,n)for n in range(3)]),want=prefix(b['bids']-b['exits']))
def run():
    rolesdir.mkdir(exist_ok=True);p=read_json(panel/'protocol.json')
    p.update(strategy_id='Z8.WX18-functions',data_visibility=dict(parent=verified(panel),wx15=verified(cycle),source=digest(Path(__file__))))
    p['parameters'].update(clocklag=clocklag,interpretation='水为最近窗口内有净退出且最近完成期无卖出余量。第三仓取开盘净确认，V7仅名义缩减代理。日周月活动按各自已完成共同期持有；价格时钟另列。火、土分仓用实际净对数贡献。活动并行，首次出现也可以跳过或重复。不强制唯一类别。多周期方向比较日周月，另用固定四资产与固定三币、阈值1.5和2.5反证。')
    freeze(rolesdir,p)
    markers=[];coverage=[];mix=[];cross=[];money=[];native=[];cohorts=[];samples=[]
    for c in cost:
        z,a,b=inputs(c);ds=z['ds'];n=len(ds);stream=streams(c,z,a,b);saved={}
        for tf in periods:
            flags,v,idx=state(z,a,b,tf)
            saved.update({tf:flags,tf+'v':v,tf+'i':idx})
            for t in np.flatnonzero(idx==np.arange(n)):
                for j,s in enumerate(sleeves):
                    key=['crypto','semi','third'][j];m=market(z,j,tf)[t]
                    markers.append(dict(cost=c,sleeve=s,clock=tf,i=t,day=ds[t],market_cut=z[key+tf+'cut'][t],phase=phase_name(t),
                        direction=int(m),**dict(zip(word,flags[t,j])),**dict(zip(['liquid','unfilled','added','profit','peak','kept','trim'],v[t,j]))))
            for ph,l,h in spans:
                take=np.flatnonzero((idx==np.arange(n))&(np.arange(n)>=l)&(np.arange(n)<h))
                for j,s in enumerate(sleeves):
                    fn=flags[take,j]
                    coverage.append(dict(cost=c,sleeve=s,clock=tf,phase=ph,n=len(fn),concurrent=sum(fn.sum(1)>=2),zero=sum(fn.sum(1)==0),
                        **dict(zip(word,fn.sum(0)))))
                for k in ks:
                    reg=np.column_stack([market(z,j,tf,k)for j in range(3)])
                    for pair in product([-1,1],repeat=3):
                        ids=np.flatnonzero((reg==pair).all(1)&(np.arange(n)>=l)&(np.arange(n)<h))
                        if not len(ids):continue
                        part=b['log'][ids].sum(0)
                        mix.append(dict(cost=c,k=k,phase=ph,clock=tf,first=pair[0],second=pair[1],third=pair[2],n=len(ids),count=sum(np.diff(np.r_[-2,ids])>1),
                            c_log=part[0],v_log=part[1],a_log=part[2],total=part.sum(),daily=part.sum()/len(ids),third_used=stream['gross'][ids+1,2].mean(),risk=stream['pressure'][ids+1].max()))
                for j,s in enumerate(sleeves):
                    v0=np.column_stack([market(z,j,t)for t in periods])
                    ix=np.arange(max(l,1),h)
                    if tf=='D':
                        for label,f in [('up',(v0==1).all(1)),('down',(v0==-1).all(1)),('conflict',(v0.min(1)<0)&(v0.max(1)>0))]:
                            use=ix[f[ix]]
                            if len(use):
                                part=b['log'][use,j]
                                cross.append(dict(cost=c,phase=ph,sleeve=s,context=label,n=len(use),runs=sum(np.diff(np.r_[-2,use])>1),
                                    daily=part.mean(),sum=part.sum(),nominal=stream['gross'][use,j].mean()))
        store(rolesdir/(c+'.npz'),**saved,**stream,ds=ds)
        # Supporting proxy check on the native short window. Distinct ledgers, no matching of assumed positions to claims of actual fills.
        for s in sleeves:
            q=[r for r in data(panel,'native')if r['cost']==c and r['sleeve']==s]
            x=np.array([[float(t[n])for n in ['add','sell','filled_add','filled_sell']]for t in q])
            v=x.sum(0)
            native.append(dict(cost=c,sleeve=s,n=len(q),sell_days=sum(x[:,1]>1.e-6),buy_days=sum(x[:,0]>1.e-6),sell_gap=sum(x[:,1]-x[:,3]>1.e-5),buy_gap=sum(x[:,0]-x[:,2]>1.e-5),
                 sell=ratio(v[3],v[1]),buy=ratio(v[2],v[0]),release=sum((x[:,3]-x[:,2]).clip(min=0))))
        trace=a['trace'];hit=b['budget'];need=(trace[:,2]-trace[:,3]).clip(min=0)*size
        confirmed=np.minimum(need,trace[:,5])
        gain=np.maximum(0.,hit[:-1,2]-hit[1:,2])
        for ph,l,h in spans:
            x=slice(l,h);r=slice(l,min(h-1,len(gain)))
            money.append(dict(cost=c,phase=ph,n=h-l,need_days=sum(need[x]>1.e-6),needed=sum(need[x]),confirmed=sum(confirmed[x]),ratio=ratio(sum(confirmed[x]),sum(need[x])),
                settled=sum(trace[x,7]),reserve=trace[x,1].mean(),deployed=trace[x,4].mean()/size,over=sum(trace[x,2]>trace[x,0]+1.e-7),
                reallocated=sum(gain[r]),after=min(len(gain[r]),int(sum(gain[r]>1.e-5))),linked=np.minimum(gain[r],confirmed[r]).sum(),linked_n=sum(np.minimum(gain[r],confirmed[r])>1.e-5)))
        for i in range(len(gain)):
            if max(gain[i],confirmed[i])<1.e-5:continue
            cohorts.append(dict(cost=c,signal=ds[i],mature=ds[i+1],need=need[i],confirmed=confirmed[i],next_core=gain[i],joint=min(gain[i],confirmed[i]),reserved_before=hit[i,2],reserved_after=hit[i+1,2]))
        for j in range(3):
            for tf in periods:
                dirs=market(z,j,tf)
                for i in np.flatnonzero(np.diff(dirs)!=0)+1:
                    if dirs[i-1]==0 or i+21>=n or i<982<i+21:continue
                    change=stream['market'][i+21,j]-stream['market'][i,j]
                    samples.append(dict(cost=c,phase=phase_name(i),sleeve=sleeves[j],clock=tf,i=i,day=ds[i],direction=dirs[i],price21=np.expm1(change),log21=stream['power'][i+21,j]-stream['power'][i,j]))
    for name,rows in [('functions',markers),('coverage',coverage),('triple',mix),('resonance',cross),('money',money),('receipt',cohorts),('native',native),('anchors',samples)]:rowsave(rolesdir,name+'.csv',rows)
    finish(rolesdir,dict(origins=len(markers),forward=0));print(verified(rolesdir))
if __name__=='__main__':run()
