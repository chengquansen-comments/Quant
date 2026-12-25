"""Frozen joint Z8 portfolio trials, no live access."""
from .z8_jmix import *
from . import z8_jmix as model,z8_regime361_run_r1 as last,z8_transfer_inputs as transfers
import os
from collections import Counter
probe=[base,vote,mean,style,*primary]
extra=root.with_name('z8-jmix195-check_20261225')
eventrefs={j1:[base,style,vote],j2:[base,style,mean],j3:[base,style,j1]}
def protocol():
    parents=[du.root,du.native,du.pre.root,du.inputs.out,du.panel.out,st.out,cyc.out,st.parent.out,st.root,st.pct.root,st.arc.out,st.diagnostic.out,st.jt.out,last.out,transfers.out,root.with_name('z8-midmonth195-198_20261224'),root.with_name('z8-regime362-native-r2_20261225')]
    for n,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/n)==h
    files=[Path(__file__),*[Path(k.__file__) for k in [model,du,du.guard,du.settled,du.signal,st,st.alloc,st.logic,st.jt,cyc,cyc.logic,quotes,nt]]]
    ev={f.name:verify(f)for f in parents}
    prior=read_json(du.root/'protocol.json')
    support=prior['parameters']['coverage']
    supplies=[item for s in [st.out,cyc.out]for item in data(s,'support') if item['key'] in (mean,original)]
    return dict(strategy_id='Z8.J01-J06-195-combine',strategy_version='0.1.0',baseline=style,controls=controls,variants=spec,windows=prior['windows'],capital=100000,costs=du.u.COST,
      parameters=dict(primary=primary,neighbors=neighbors,events=groups(),eventrefs=eventrefs,conditions=conditions,existing_support=support,coin_support=supplies,native=nt.sizes,
        hypothesis='195闲置时多期限低波动投票分配增强，355独立调整加密相对强弱的响应期。若两者对同一风险重复反应，增量将无法抵偿换手和旧仓占用。另将同号351多期均分与355分数各半后只执行一次332，不叠加名义。中心25日取最近355研究基线，20日原始版和16日均保留。',
        rules='原195去BRK、闲置留现，保留实际库存未退出时的本金占用。J01 在355之上加入351投票；J02 将趋势351与355各半；J03 同时使用两项351；J04到J06为同额归因对照。每个增强点由63、126、252日低波动投票分配，每份5个倍率点，15点为目标上限，单轮升5降10，新增名义不超账户5%。仍受原分档压力和第三仓预留限制。355继承314日线许可、332弱转强与345首挂。'),
      execution=prior['execution']+' 本研究固定在三份已见账本共同终点，不把2026-12-24的时钟回填至旧历史。195原执行和投票单项用V18，周期策略沿用原345。资金连续复合，按历史逐日定点。half只允许减半减仓，stuck在轮换时阻断减仓。持续复用同一核心库存和第三仓余额。仅历史模拟。',
      scoring='预定J01为主，J02/J03独立对照。相对355、195与另一组件均看双成本净增量。继承主压年化均增20点且自然日回撤不升或回撤少5点且年化不降门槛。按双成本较低共同Calmar；原13组合并风险区间，交叉撤最佳及前三重新成交，各年切回355，平均敞口匹配，延迟，邻域，126及252首尾，扩展与504训练自631起每126隔一期重选。既有同窗族及新族6/8块PBO和DSR。94期原生四本金；同篮子五组替换；已见历史，无独立前瞻，不自动晋级。',
      data_visibility=dict(parent=ev,code={p.name:digest(p)for p in files}))
def worker(job):
    c,k,case=job
    y=engine(c,k,case)
    row=du.metric(c,k,case,y);a=y.source
    dd=1-y.calendar/np.maximum.accumulate(y.calendar)
    row.update(runs20=sum(np.maximum.reduceat(dd,np.flatnonzero(dd==0))>=.20),days20=sum(dd>=.20),peakgross=max(y.gross),
        crypto_fee=sum(-v[10]/v[2]for v in a['ledger']),crypto_fund=sum(-v[9]/v[2]for v in a['ledger']),
        thirdfee=y.third_turn.sum()*du.u.COST[c],resizefee=sum(o['resize']for o in y.trace)*du.u.COST[c],
        legs_fee=sum(o['fee'] for o in y.trace),maxslot=max(o['slots']for o in y.trace))
    if case=='normal' and k in controls:
        n,t=reference(k,c)
        np.testing.assert_allclose(y.nav,n,rtol=1e-11);np.testing.assert_allclose(y.calendar,t,rtol=1e-11)
    split=du.dates.index('2025-09-05')
    for ph,lo,hi in [('pre',0,split),('post',split,len(du.dates)-1)]:
        m=gate.engine.nav_stats(y.nav[lo:hi+1],du.dates[lo:hi+1])
        cal=y.calendar[du.ctx[c,'funded'].ix[lo]:du.ctx[c,'funded'].ix[hi]+1]
        row[ph+'_dd']=max(1-cal/np.maximum.accumulate(cal))
        row[ph+'_cagr']=m['cagr']
    flow=np.asarray(a['flows']);legs=np.asarray(a['legs'])
    row.update(crypto_net=legs[:,0].sum(),v7_net=legs[:,1].sum(),third_net=legs[:,2].sum())
    detail=[]
    if k in probe and case=='normal':
        for i,o in enumerate(y.trace):
            detail.append(dict(key=k,cost=c,day=du.dates[i],nav=y.nav[i+1],equity=y.nav[i],gross=y.gross[i+1],crypto=legs[i,0],v7=legs[i,1],third=legs[i,2],locked=flow[i,3],principal=flow[i,2],third_mark=flow[i,4],**{q:o[q]for q in ['reserve','prior','room','clear','requestC','requestV','cratio','vratio','margin_fraction','extraC','extraV','resize','slots','fee']}))
    return row,(y.nav,y.calendar,y.gross,legs,y.reserve,y.exp,y.turn),detail
def run():
    root.mkdir(exist_ok=True)
    with du.u.r.catalog_lock(root):
        freeze(root,protocol())
        state=prepare()
        for c in cost:
            store(root/(c+'_targets.npz'),keys=list(du.control[c]),targets=np.stack(list(du.control[c].values())),dates=du.dates)
        jobs=[(c,k,t)for k in spec for c in cost for t in (conditions if k in probe else ['normal'])]
        results=[]
        with ProcessPoolExecutor(5,initializer=boot,initargs=(state,))as pool:
            for i,v in enumerate(pool.map(worker,jobs)):
                results.append(v)
                if i%8==0:print(i+1,len(jobs),v[0]['key'],flush=True)
        rowsave(root,'metrics.csv',[u[0]for u in results])
        rowsave(root,'ledger.csv',[l for u in results for l in u[2]])
        store(root/'paths.npz',dates=du.dates,**{n:np.stack([q[1][j]for q in results])for j,n in enumerate(['nav','cal','gross','legs','reserve','exp','turn'])})
        finish(root,dict(jobs=len(jobs),controls=controls,forward=0))
        print(verify(root))
if __name__=='__main__':run()
