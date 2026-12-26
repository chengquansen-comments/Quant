"""WX20A. Opportunity paths at fixed common-close clocks. No trading signals."""
from .z8_wx18_functions import *
from . import z8_wx19_context as previous,z8_wx19_power as earlier,z8_jf21_efficiency as raw21,z8_jf29_forces_r2 as raw29
from .z8_wx14_lead_r2 import auc
from .z8_wx03_review_r2 import ratio
import json
prefix20='z8-wx20-'
def dest(label):return R/(prefix20+label+'_20261226')
source=dest('opportunity');test=dest('forecast');cases20=dest('phases');final=dest('research')
universe=['crypto','v7','third','three','four','BTC','ETH','SOL','HYPE','SOXX','SMH','LLY','GLD','SLV','BNO','SPCX','ANT']
group=[0,1,2,0,2,0,0,0,0,1,1,2,2,2,2,2,2]
groups20={'markets':[0,1,2],'stable':[3,1,4],'legs':list(range(5,17)),'coin':[5,6,7,8],'chip':[9,10],'sat':[11,12,13,14,15,16]}
width=[5,21,63];variants20=[(5,1,1.),(21,1,1.),(63,1,1.),(21,1,.75),(21,1,1.25),(21,2,1.)]
def protocol():
    assert registration.configuration()['strategy']==j1 and not registration.configuration()['orders_enabled']
    prices=read_json(cycle/'protocol.json')
    assert digest(st.diagnostic.prices)==read_json(clocks.cycle_dir/'protocol.json')['data_visibility']['crypto']
    return dict(strategy_id='Z8.WX20A-opportunity',strategy_version='1.0.0',baseline=j1,controls=[j1],capital=size,costs=du.u.COST,
      variants={f'Z8.WX20A-h{h}-lag{l}-b{x}@1.0.0':[h,l,x]for h,l,x in variants20},windows=prices['windows'],
      data_visibility=dict(sources={q.name:verified(q)for q in [previous.snapshot,earlier.forecast,rolesdir,panel,cycle,raw21.study,raw29.panel,ledger.out]},legs=verify(thirdpanel),price=read_json(clocks.cycle_dir/'protocol.json')['data_visibility']['crypto'],script=digest(Path(__file__))),
      parameters=dict(universe=universe,groups=groups20,spans=spans,variants=variants20,primary=[21,1,1.],question='在机会与可用额度分开后，资产自己的长期趋势、压缩、推进效率、风险释放和修复，能否比短期趋势与波动更早识别上行空间先兑现且利润能保留的状态？高点先到不等于最终获利。独立考察上行空间、下行风险、终值与机会强度。',
        panel='三主市场采用既有真实入篮变化，另算始终三币与四种老资产作为市场反证。BTC、ETH、SOL、HYPE、SOXX、SMH 及第三仓六种代理只用已有收盘价。每条腿需连续252个共同收益，不回填上市前或入篮前价格；列示各腿有效长度。不能交易的指数仅用于测量。量价仅限有同口径冻结量的加密腿，其他市场不填虚拟量。',
        target='在第t个共同收盘记录已知特征，从t+1共同收盘价开始到此后5/21/63期。收益和路径转成对数，边界为截至t的过去63期对数波动乘根号跨度。上行边界先触及且终点高于起点为有效上行；下边界先达、均未达和冲高回落分列。0.75/1.25倍、滞后两期另列。未触发和失败均进入分母。只看收盘，窗口不得跨第982期。另记终值、未来极值、到达前不利变动及风险单位净收益。',
        features='统一按截至当前收盘的已完成日线。基准为5/21期风险归一动量、21和63期波动。木火趋势存量以跳过近21期的126和252动量及126期高点距离计；蓄势为5/21相对63波动压缩、21相对63价格区间收窄；推进为净收益除路径长度以及上下行推进差异；金到木的修复用低位回升、前段回撤、下行波动减缓和低点抬升；新趋势用短期突破、趋势方向切换和推进改善。水用已完成的加密原生日成交额、主动买入差及相同成交量下的有向推进。无币种例外。'),
      execution='沿用纽约共同日时钟及当时已完成的UTC20加密日线，周末不额外决策。没有买卖点、交易或资金分配变更。只评价市场和历史账本，不把价格标签当作净回报。',
      scoring='已见历史研究。先冻结数据与标签，再冻结模型、外推与反证标准。通过机会判别验证后方可立项新配额。无独立前瞻。')
def inputs20():
    Z=dict(np.load(cycle/'states.npz'));ds=Z['ds']
    with np.load(panel/'third.npz')as z:Z.update(dict(z))
    with np.load(raw21.study/'inputs.npz')as z:
        cx=z['log'][:4].T;cut=z['cut'][:4].T;assert np.array_equal(ds,z['dates'])
    stamps=clocks.du.u.official.x.PH.F.schedule('2020-10-05',str(ds[-1]))
    quotes,_,sources=clocks.locally(clocks.mv.inputs,RECENT=clocks.old24.recent)({d:v for d,v in stamps.items()if d<=ds[-1]})
    check=read_json(cycle/'protocol.json')['data_visibility']['etf']
    assert all(check[k.name]==v and digest(k)==v for k,v in sources.items())
    semi=np.log([[quotes[s][d]for s in ('SOXX','SMH')]for d in ds])
    with np.load(thirdpanel/'main.npz')as z:
        assert z['assets'].tolist()==universe[11:]and np.array_equal(ds,z['dates'])
        sat=np.log(z['px'][-len(ds):])
    x=np.column_stack([Z['cryptoD'],Z['semiD'],Z['thirdD'],Z['threeD'],Z['fourD'],cx,semi,sat])
    assert np.isfinite(x[:,:5]).all() and np.isnan(x[:982,8]).all()
    np.testing.assert_allclose(x[:,1],semi.mean(1),atol=1.e-10)
    np.testing.assert_allclose(np.diff(x[:,2]),np.nanmean(np.diff(sat,axis=0),axis=1),atol=1.e-10)
    np.testing.assert_allclose(np.diff(x[:,0]),np.nanmean(np.diff(cx,axis=0),axis=1),atol=1.e-9)
    np.testing.assert_allclose(np.diff(x[:,3]),np.diff(cx[:,:3],axis=0).mean(1),atol=1.e-9)
    return x,ds,cut,Z
columns='m5 m21 v21 v63 trend126 trend252 fromHigh vol5 vol21 width eff5 eff21 balance bounce earlierDD easing higherLow breakout turn accel'.split()
def features20(p):
    n=len(p);v=np.full((n,len(columns)),np.nan)
    if n<=252:return v
    r=np.diff(p);u=np.lib.stride_tricks.sliding_window_view(r,252);q=np.lib.stride_tricks.sliding_window_view(p,253)
    def run(h,lag=0):return u[:,-h-lag:252-lag]
    def px(h,lag=0):return q[:,-h-lag:253-lag]
    def sd(h):return run(h).std(1,ddof=1).clip(min=1.e-7)
    def mom(h,lag=0):return run(h,lag).sum(1)/(vol*np.sqrt(h))
    def eff(h,lag=0):
        w=run(h,lag);return w.sum(1)/np.maximum(abs(w).sum(1),1.e-9)
    def down(h,lag=0):return np.sqrt((run(h,lag).clip(max=0)**2).mean(1))
    vol=sd(63);scale=vol*np.sqrt(21)
    y=px(63);s=run(21);rms=np.sqrt(np.mean(s*s,1)).clip(min=1.e-9)
    low=px(21).min(1)
    x=np.column_stack([mom(5),mom(21),np.log(sd(21)),np.log(vol),
      mom(105,21),mom(231,21),(p[252:]-px(126).max(1))/(vol*np.sqrt(126)),
      np.log(vol/sd(5)),np.log(vol/sd(21)),np.ptp(px(21),axis=1)/np.ptp(y,axis=1).clip(min=1.e-8),
      eff(5),eff(21),(np.sqrt(np.mean(s.clip(min=0)**2,1))-down(21))/rms,
      (p[252:]-low)/scale,(px(63,5).max(1)-p[247:-5])/(vol*np.sqrt(63)),
      (down(21,5)-down(5))/vol,(low-px(21,21).min(1))/scale,
      (p[252:]-px(21,1).max(1))/scale,mom(5)-mom(21,5),eff(5)-eff(5,5)])
    assert np.isfinite(x).all()
    v[252:]=x;return v
def water(cut):
    names=['turnover','imbalance','impact','absorb']
    output=np.full((len(cut),4,len(names)),np.nan);asof=np.full(cut.shape,'',dtype='U10')
    data0=data(raw29.panel,'volume')
    for j,name in enumerate(universe[5:9]):
        rows=[r for r in data0 if r['asset']==name]
        days=np.array([q['day']for q in rows])
        vol,buy,dollars,px=[np.array([float(q[k])for q in rows])for k in ['volume','buy','approx','contract_close']]
        dx=np.diff(np.log(px))
        for t,i in enumerate(np.searchsorted(days,cut[:,j],side='right')-1):
            if i<63 or not cut[t,j]:continue
            asof[t,j]=days[i];assert days[i]<=cut[t,j]
            sl=slice(i-4,i+1)
            turn=dollars[sl].mean()/dollars[i-25:i-4].mean()
            flow=2*buy[sl].sum()/vol[sl].sum()-1.
            delta=dx[i-5:i].sum()/(np.std(dx[i-63:i],ddof=1)*np.sqrt(5))
            output[t,j]=np.log(turn),flow,delta/turn,-flow*abs(flow)*turn/(1+abs(delta))
    return output,asof,names
def label(x,v,h,delay,bound):
    # vectorized across all series; close t+delay is the hypothetical observation origin, not a limit fill.
    ret=np.lib.stride_tricks.sliding_window_view(x[delay:],h+1,axis=0)
    r=ret-ret[:,:,:1];n=len(r);vol=np.exp(v[:n,:,3])*np.sqrt(h)
    a=r/vol[:,:,None]
    up=np.where(a>=bound,np.arange(h+1),h+1).min(2)
    dn=np.where(a<=-bound,np.arange(h+1),h+1).min(2)
    first=up<dn;last=a[:,:,-1]
    peak=np.argmax(a,axis=2)
    before=np.where(np.arange(h+1)<=peak[:,:,None],a,np.inf).min(2)
    valid=np.isfinite(r).all(2)&np.isfinite(vol)
    split=(np.arange(n)<982)&(np.arange(n)+h+delay>982)
    valid[split]=False
    y=np.stack([first&(last>0),dn<up,(up==dn),first&(last<=0),last>0,last,a.max(2),-a.min(2),-before,
        np.expm1(r[:,:,-1]),np.expm1(r.max(2)),-np.expm1(r.min(2)),vol,up,dn],axis=2)
    y[~valid]=np.nan
    return y
ynames='success lower neither fade positive end high low before ret up down scale t_up t_dn'.split()
def run():
    source.mkdir(exist_ok=True);freeze(source,protocol());print('sealed',flush=True)
    px,ds,cut,z=inputs20()
    bank=np.full((*px.shape,len(columns)),np.nan);coverage=[];records=[]
    for j,nm in enumerate(universe):
        ix=np.flatnonzero(np.isfinite(px[:,j]));lo=int(ix[0])
        assert np.all(np.diff(ix)==1)
        bank[lo:,j]=features20(px[lo:,j])
        for i in [504,981,1100,1271]:
            if i>lo:np.testing.assert_allclose(features20(px[lo:i+1,j]),bank[lo:i+1,j],equal_nan=True)
    w,asof,wn=water(cut)
    yy={}
    for q,(h,d,k) in enumerate(variants20):
        y=label(px,bank,h,d,k);yy['y'+str(q)]=y
        valid=np.isfinite(y[:,:,0]);assert np.all(np.sum(y[valid][:,:4],axis=1)==1)
        for j,nm in enumerate(universe):
            for ph,l,r in spans:
                ok=np.flatnonzero(valid[:,j]&(np.arange(len(y))>=max(l,504))&(np.arange(len(y))+h+d<=r))
                coverage.append(dict(name=nm,phase=ph,q=q,h=h,lag=d,bound=k,known=np.isfinite(px[:,j]).sum(),n=len(ok),non=len(disjoint(ok,h)),start=ds[ok[0]] if len(ok)else None,last=ds[ok[-1]] if len(ok)else None,
                  **{z:int(np.nansum(y[ok,j,i]))for i,z in enumerate(ynames[:4])}))
        if q==1:
            for i,j in zip(*np.nonzero(valid)):
                records.append(dict(i=i,day=ds[i],entry=ds[i+d],last=ds[i+d+h],name=universe[j],phase=phase_name(i),**dict(zip(ynames,y[i,j]))))
    store(source/'features.npz',dates=ds,px=px,x=bank,names=universe,cols=columns,water=w,water_names=wn,cut=cut,asof=asof,**yy)
    rowsave(source,'coverage.csv',coverage);rowsave(source,'targets.csv',records)
    finish(source,dict(records=len(records),forward=0));print(verified(source))
if __name__=='__main__':run()
