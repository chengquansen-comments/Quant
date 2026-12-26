"""JF21. Sealed, causal price efficiency diagnostics. No portfolio targets."""
from . import z8_jd01_inputs_r2 as jd
from .z8_jd00_scan import (np,Path,Counter,product,cat,read_json,verified,verify,digest,freeze,finish,store,rowsave,
    readw,root,coins,j1,up,cost,registration,st,market38,spans,atomic_write,canonical)
study=root.with_name('z8-jf21-efficiency_20261226')
events=root.with_name('z8-jf22-23-states_20261226')
proof=root.with_name('z8-jf23-audit_20261226')
assets=list(coins)+['SOXX-SMH']
sizes0=[(21,5),(5,5),(10,5),(16,5),(26,5),(63,5),(21,3),(21,7)]
horizons=[1,5,10,21,63]
states={1:'旺火',2:'虚火',-1:'强金',-2:'弱金'}
modes=['strict','efficiency','opposite']
def version(n,g,m):return f'Z8.JF{n:02d}-{g[0]}-{g[1]}-{m}@0.1.0'
def protocol():
    p=read_json(jd.scan/'protocol.json')
    assert registration.configuration()['strategy']==j1
    assert digest(st.diagnostic.prices)==p['data_visibility']['prices']
    src={q.name:verified(q)for q in [jd.scan,jd.runpath,jd.inp,market38.cycle_dir]}
    src[st.arc.out.name]=verify(st.arc.out)
    p.update(strategy_id='Z8.JF21-efficiency',strategy_version='0.1.0',controls=[j1,up],
      variants={version(j,g,m):[j,*g,m] for j in (21,22,23)for g in sizes0 for m in (['distribution'] if j==21 else modes)},
      parameters=dict(windows=sizes0,primary=[21,5,5],forward=horizons,states={str(k):v for k,v in states.items()},split=982,
        universe=assets,blocks=[63,126],seed=212223,replications=5000,folds=[0,504],start=504,stride=126,
        rule='E=日对数收益之和/日对数收益绝对值之和。U、D为全窗正部、负部二阶均方根。t与t-g同向，方向波动增加时，上涨用E、下跌用−E作为方向效率。效率增加且反向波动未增为强，效率降低且反向波动增加为弱。其余未分型。另列只按效率和只按反向波动的消融。双零记0。相邻滚动一期无法令U与D同时增，不设g=1。',
        outcomes='前向同币收盘收益、正向胜率、盈亏比、最大有利不利、尾部最差5%平均。状态首次出现，单资产同类同跨度不可重叠，重叠跨币按日期等权后统计。跨分段标签剔除，真转入不因分段重置。前后段分列；另列同篮子前三币及逐币撤回、逐年撤回。分块重采样以同一日期为单元。J01与JV01净现金贡献只作可操作性核对。',
        oos='以同一套系数拟合四币日历均权的线性预测，目标是未来同币对数收益。动量、正负天数、双均线、波动和上下行偏向及变化作对照。依次加入效率及变化、四状态。扩展及504期滚动，126步更新，隔离训练末端标签。跨期预测误差不作独立样本，列同日价格预测及状态子样本。V7仅以SOXX、SMH几何均价作外部迁移检验。'),
      execution='纯观察，未产生买卖或候选。2021-10-06至2026-12-10。加密完整UTC20日收盘形成特征，按纽约共同决策最新可见日期取值，提前收盘沿用已见日。周末不独立计远期收益。HYPE仅2025-09-05收盘起有资格，此前真实数据只作预热。同币种同函数。半导体用纽约实际常规收盘。复用两档原7.5万固定执行规模，无策略收益外推。',
      scoring='JF22预期旺火收益高于虚火，JF23预期弱金高于强金。主检验21期、回看变化5期、前向5期；均值中位同向，前后段、邻档16/26与3/7、逐币及逐年撤回同向，63和126期日历块95%区间下界均正；两种时序预测加特征在两段均改善，核实增量。任一缺失不进入对应交易设计。全为已见历史，独立前瞻0；无新交易路径，PBO、DSR及策略验收不适用。',
      data_visibility=dict(sources=src,price=digest(st.diagnostic.prices),clock=digest(Path(market38.__file__)),code=digest(Path(__file__))))
    return p
def lag(x,g):return np.r_[np.full(g,np.nan),x[:-g]]
def measure(log,n,g):
    def avg(v,k):
        return np.r_[np.full(k-1,np.nan),np.lib.stride_tricks.sliding_window_view(v,k).mean(1)]
    daily=np.diff(log,prepend=np.nan)
    m=log-lag(log,n);total=avg(abs(daily),n)*n
    e=np.divide(m,total,out=np.zeros_like(m),where=total>1.e-14)
    u=np.sqrt(avg(np.maximum(daily,0.)**2,n));d=np.sqrt(avg(np.minimum(daily,0.)**2,n))
    x=(u-d)/np.maximum(u+d,1.e-14)
    px=np.exp(log)
    de=e-lag(e,g);du=u-lag(u,g);dd=d-lag(d,g)
    s=np.sign(m)
    test=(s*lag(m,g)>0)&(np.where(s>0,du,dd)>0)
    ri=np.where(s>0,dd,du)
    power=s*de
    output=dict(E=e,U=u,D=d,X=x,mom=m,breadth=avg(np.sign(daily),n),ma=np.log(avg(px,g)/avg(px,n)),vol=np.hypot(u,d),
        de=de,du=du,dd=dd,dx=x-lag(x,g),dx0=lag(x,g),direction=s,eligible=test)
    for mode,a,b in [('strict',(power>0)&(ri<=0),(power<0)&(ri>0)),('efficiency',power>0,power<0),('opposite',ri<=0,ri>0)]:
        output[mode]=np.select([test&a,test&b],[s,2*s],default=0).astype(int)
    return output
def raw():
    ds,tapes,hashes=market38.clocks();a=tapes[0,'D']
    seen=a[0][a[2]].tolist();p=st.diagnostic.load()
    assert seen==[v['cut']for v in jd.data(st.arc.out,'main_frames')][:len(ds)]
    assert all(d<=t for t,d in zip(ds,seen))
    tape=[]
    for name in coins:
        prices=p[name+'USDT']
        days=np.array(sorted(t for t in prices if t<=ds[-1]))
        v=np.log([prices[t] for t in days]);loc=np.searchsorted(days,seen,side='right')-1
        tape.append((days,v,loc))
    tape.append(tapes[1,'D'])
    return ds,tape
def run():
    study.mkdir(exist_ok=True);p=protocol()
    ds,tapes=raw()
    assert len(ds)==1301 and ds[982]=='2025-09-05'
    with np.load(jd.inp/'main.npz')as a:assert a['dates'].tolist()==ds
    freeze(study,p)
    rows=[];coverage=[];series=[];nT=len(ds)
    log=np.full((len(assets),nT),np.nan);dates=np.full(log.shape,'',dtype='U10')
    bank={}
    for j,(days,v,ix) in enumerate(tapes):
        start=982 if assets[j]=='HYPE'else 0
        t=ix[start:]
        assert min(t)>=70 and np.all(days[t]<=np.array(ds[start:]))
        log[j,start:]=v[t];dates[j,start:]=days[t]
        for n,g in sizes0:
            obj=measure(v,n,g)
            for at in (1090,len(ds)-2):
                short=measure(v[:ix[at]+1],n,g)
                for key,val in short.items():np.testing.assert_allclose(val,obj[key][:len(val)],atol=1.e-13,rtol=0,equal_nan=True)
            for k,q in obj.items():
                y=bank.setdefault(f'{k}_{n}_{g}',np.full(log.shape,np.nan))
                y[j,start:]=q[t];assert np.isfinite(y[j,start:]).all()
            X={k:q[t]for k,q in obj.items()}
            assert max(abs(X['E']))<=1+1.e-10
            for ph,l,h in spans:
                l=max(l,start)
                if l>=h:continue
                e=X['E'][l-start:h-start];x=X['X'][l-start:h-start]
                rows.append(dict(asset=assets[j],phase=ph,n=n,g=g,count=len(e),mean=e.mean(),positive=(e>0).mean(),absmean=abs(e).mean(),correlation=np.corrcoef(e,x)[0,1],
                    **{'p'+str(z):np.percentile(e,z)for z in [10,25,50,75,90]}))
                for name in modes:
                    y=bank[f'{name}_{n}_{g}'][j]
                    for st0 in states:
                        r=y[l:h]==st0
                        left=np.flatnonzero(r&~np.r_[bool(l>start and y[l-1]==st0),r[:-1]])+l
                        coverage.append(dict(asset=assets[j],phase=ph,n=n,g=g,mode=name,kind=states[st0],days=r.sum(),other=(~r).sum(),episodes=len(left),years=dict(Counter(ds[i][:4]for i in left))))
            if (n,g)==sizes0[0]:
                for i in range(start,nT-1):
                    series.append(dict(asset=assets[j],day=ds[i],cut=days[ix[i]],close=np.exp(log[j,i]),**{key:val[i-start]for key,val in X.items()}))
    for name,q in [('distribution',rows),('coverage',coverage),('series',series)]:rowsave(study,name+'.csv',q)
    store(study/'inputs.npz',dates=ds,cut=dates,log=log,**bank)
    finish(study,dict(assets=assets,periods=len(ds)-1,forward=0));print(verified(study))
if __name__=='__main__':run()
