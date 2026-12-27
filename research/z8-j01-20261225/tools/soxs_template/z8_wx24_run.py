"""WX24 factorial replay, J01 shadow signals only."""
import sys
sys.setrecursionlimit(5000)
from . import z8_jd01_run as d,z8_jv_run as v,z8_wx01_ledger as w,z8_wx23_fixed as e,z8_wx03_review_r2 as review,z2_robustness as rb
from pathlib import Path
import numpy as np, time, json
from functools import lru_cache
from datetime import date
P=w.R/'z8-wx24-factorial_20261227'
j=d.j1;V='Z8.JV04-up100@0.1.0';D=d.primary[2]
keys=['J','V','D','VD','E','VE','DE','VDE','VDElo','VDEhi']
trials={'J':j,'V':V,'D':D}|{k:'Z8.WX24-'+k+'@1.0.0'for k in keys[3:]}
cases=['normal','delay','half','stuck']
blocks=d.read_json(d.runpath/'protocol.json')['parameters']['events']
def proto():
    assert not w.registration.configuration()['orders_enabled']
    return dict(strategy_id='Z8.WX24-factorial',strategy_version='1.0.0',baseline=j,controls=[j,V,D],variants=trials,capital=75000,costs=d.du.u.COST,windows=['2021-10-06','2025-09-05','2026-12-10'],
      data_visibility=dict(sources={p.name:w.verified(p)for p in [d.inp,v.inp,d.runpath,v.runpath,e.high23,e.base22,e.source,d.scan]},script=w.digest(Path(__file__)),code={Path(x.__file__).name:w.digest(Path(x.__file__))for x in [d,v,d.simulator30,d.prior44,e,rb]}),
      parameters=dict(cases=cases,blocks=blocks,keys=keys,
       test='检验JV04上行100、JD03多周期与WX23E新高利润保护单独和共同是否改善J01。V使用完整JV04，D在所属篮子上按原信号重算。E只限V7，所有组合用同一冻结J01影子输入。收益不回流第三仓，原预留及实际库存占用保留。假设回吐风险保护会减少回撤，若反弹损失或重复收缩抵消则拒绝。',
       rule='从504期起每126期用标签已成熟的J01新高训练原WX23E双模型。新高且21期V7贡献正，加入利润预测的五期下探大于简化风险对照时，限制V7当期允许目标的比例为预测差除两预测之和，最多15%。首步最多2.5个百分点，往后只在再次确认时追加2.5点，重新确认时也可缩小保护。五期有效，过期每期恢复5点，邻档步长及上限同比乘0.5、1.5。每档从当前授权目标起算，绝不超出授权。首报后下一共同收盘执行。保留所有末端未到期信号，不用未来结果选择日期。已见历史，不独立前瞻。',
       audit='双成本较低Calmar，主检验VDE相对J01及VD。分解三开关对数终值、J01回撤及初三期恢复，双成本与入篮前后。延迟、减半、阻塞，主版额外V7半成交与两次退出阻塞。等平均总敞口净收益比例对照仅作归因。按原13段撤回最大与前三贡献块、按年份剔除。首尾126/252、6/8块PBO、DSR和扩窗逐折检验。原z2-robustness@1.0.0门槛。'),
      execution='7.5万固定规模，收益复合。日线纽约共同收盘，已完成UTC20加密，小时线不择时，原345分钟成交，V7日收益和调仓费、第三仓开盘代理。',scoring='双成本Calmar改善，终值不降且回撤改善，原全部稳健门槛。无自动晋级或委托。')
@lru_cache(None)
def protect(c):
    z=dict(np.load(e.base22/(c+'.npz')));a=z['dates'];P0,_,N=e.paths23(z)
    px=np.load(e.source/'features.npz')['px'][:,1]
    sig=np.r_[np.zeros(21),np.lib.stride_tricks.sliding_window_view(np.diff(px),21).std(1,ddof=1)]
    X=np.c_[np.r_[0,z['sector']],np.r_[0,z['budget']],np.r_[0,z['both']],sig,np.r_[np.zeros(21),P0[21:]-P0[:-21]]]
    peaks=np.flatnonzero(N>=np.maximum.accumulate(N)-1.e-12);peaks=peaks[peaks>=28]
    Y=e.targets23(P0,N,np.zeros((len(a),2)),5,1)
    score=np.zeros((len(a),3))
    for t in range(504,1300,126):
        tr=peaks[(peaks+6<t)&~((peaks<982)&(peaks+6>982))]
        te=peaks[(peaks>=t)&(peaks<t+126)]
        if not len(te):continue
        for i in [0,1]:score[te,i]=e.forecast23(X,Y,te,tr,list(range(4+i)))[:,0]
        score[te,2]=X[te,-1]
    for r in w.data(e.high23,'forecasts'):
        if r['cost']==c:np.testing.assert_allclose(score[int(r['i'])],[float(r[k])for k in ['risk','gain','prior']],atol=1.e-10)
    return score
def rule(c,k):
    level=0.;last=-100;out=[];f=.5 if k.endswith('lo')else 1.5 if k.endswith('hi')else 1.
    for risk,gain,p in protect(c):
        i=len(out)
        if 'E'in k and gain>risk and p>0:
            last=i;target=min(.15,(gain-risk)/(gain+risk))*f
            level+=np.clip(target-level,-.05*f,.025*f)
        elif i-last>=5:level=max(0,level-.05*f)
        out.append(1-level)
    return np.array(out)
@lru_cache(None)
def arrays(c):
    a=d.arrays(c);b=v.arrays(c)
    ref={n:t[d.allkeys.index(j)]for n,t in a.items()}
    mix={n:t[v.allkeys.index(V)]for n,t in b.items()}
    features=dict(np.load(d.scan/'features.npz'))
    dates=np.array([x['cut']for x in w.data(w.st.arc.out,'main_frames')][:1301])
    ret={}
    for k in keys:
        x=dict(ref)
        if 'V'in k:x.update(mix)
        if 'D'in k:
            m=d.policy(features,'crypto','multi',0,x['dyn25'],dates)[0]
            x['lim']=np.repeat(m[:,None],4,axis=1)
            if k=='D':np.testing.assert_allclose(x['lim'],a['lim'][d.allkeys.index(D)])
        x['v7']=rule(c,k);ret[k]=x
    return ret
def replay(c,k,case='normal',route=None):
    bank=arrays(c);src=dict(bank[k])
    if route is not None:
        src={n:np.asarray([bank[key][n][i]for i,key in enumerate(route[:len(x)])])for n,x in src.items()}
    if case in ('vhalf','vstale'):
        cur=1.;wait=0;v7=[]
        for r in src['v7']:
            if case=='vhalf':cur+=.5*(r-cur)
            elif cur>r and wait<2:wait+=1
            else:cur=r;wait=0
            v7.append(cur)
        src['v7']=np.array(v7);case='normal'
    fn=d.locally(d.engine,arrays=lambda _: {n:x[None]for n,x in src.items()},allkeys=[j],attr=[])
    y=fn(c,j,case)
    m=d.diagnostics(y,c,75000)
    return dict(nav=y.nav,cal=y.calendar,book=m['book'],turn=y.turn,limit=src['lim'][:,0],v7=src['v7'])
def run():
    P.mkdir(exist_ok=True);w.freeze(P,proto());print('sealed',flush=True)
    d.boot(d.state())
    for c in w.cost:
        z=arrays(c)
        for case in cases+['vhalf','vstale']:
            for k in (keys if case=='normal'else keys[:8]if case in cases else ['VDE']):
                start=time.time();a=replay(c,k,case)
                if case=='normal' and k in ['J','D','V']:
                    path=(v if k=='V'else d).runpath
                    ix=next(i for i,r in enumerate(w.data(path,'metrics'))if r['cost']==c and r['key']==trials[k]and r['scenario']=='normal')
                    with np.load(path/'paths.npz')as f:
                        for n in ['nav','cal']:np.testing.assert_allclose(a[n],f[n][ix],rtol=1.e-10)
                w.store(P/f'{c}-{case}-{k}.npz',**a)
                print(c,k,case,round(time.time()-start,2),a['nav'][-1],flush=True)
    w.finish(P,dict(forward=0));print(w.verified(P))
if __name__=='__main__':run()
