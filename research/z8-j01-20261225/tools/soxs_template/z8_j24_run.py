"""Paired J01 liquidation, drawdown and early recovery tests."""
from .z8_j24_math import *
from . import z8_j24_inputs as signals,z8_j24_math as model
def protocol():
    p=read_json(m20.root/'protocol.json')
    for f,h in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==h,f
    for n,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/n)==h
    p.update(strategy_id='Z8.J22-J25',baseline=j1,controls=refs,variants=settings,
        data_visibility=dict(parent={q.name:verified(q)for q in [home,m20.root,m20.history,base21.out,event21.eventsdir,prior21.diag,du.inputs.out,du.panel.out]},etf=feeds()[2],code={**p['data_visibility']['code'],**{Path(f).name:digest(Path(f))for f in [__file__,model.__file__,signals.__file__,mv.__file__]}}),
        scoring='主验J22-24，双成本净年化不降且日历最大回撤下降5个百分点或年化增20点且日历回撤不升。非重叠126/252正倒排、全族6/8块PBO及DSR、邻域、等敞口、延迟、交叉撤销和时序外推按z2-robustness@1.0.0。按双成本较低共同Calmar选。另报10/15/20点次数、J21同窗峰谷及谷后恢复，不能把已知谷底用作信号。未通过仍完整披露。无独立前瞻。')
    p['parameters']=dict(primary=primary,neighbors=neighbors,conditions=conditions,events=groups(),support=support24(),limits=gate.LIMITS,
       hypothesis='V7同时空SOXS和多SOXL会叠加同向行业风险；单纯上限或在两标的同步转弱时限额可能减轻尾损，修复后快速加回可能减少机会成本。若收益或同敞口失败，或改善仅靠单一事件，不能替换。J25独立观察SOL存量。只用已有日线，冻结日前均为已见样本。',
       rules='以J01当期原始可用目标作影子，行业方向近似3倍乘SOXS空头及SOXL多头绝对名义之和。两者同时有仓时，J22按超出1.50倍部分同比压低整个V7，SPY不进入方向估算。倍率减幅上限50%，首次最多10点，连续加深20点，常速每天恢复5点。J23只在SOXX和SMH都收于各自5日均线下才要求减仓。J24分别叠加两者：两者同涨时恢复15点，连续同涨且均收回均线恢复25点；J22-24在有减仓后同步涨且均收回均线时解除软限额，至再度双弱或退出重叠状态。J23-24按原转弱条件解除。邻近1.25和1.75倍。J25仅当SOL与ETH都有仓时，按各自目标乘过去63共同日合约净收益下行半偏差的风险差除以合计，正值为SOL应减比例，最多50%，首次5点、连续10点、恢复5点，邻近42/84。新增现金不重复分配。原351限幅、保证金与预留先行，无方向翻转。',
       evaluation='原历史两成本连续1300期，HYPE按2025-09-05分982/318，条件不引用分界。等平均总敞口对照、单独V7等平均敞口恒定缩放、同预留现金、5种换篮子、原生94期四本金、延迟、流动性减半、5基点穿价、减仓半成、轮换阻断。历史V7为日净收益缩放，按倍率差收调拨费；vlag为仅V7限幅迟一日，vhalf为每次调整差量一半，vstale连续两次减仓不成交，均为执行代理。原生段按分钟队列复算。撤回13段逐次、前三段和年度，扩展及504滚动自631每126隔一日选J01或五个主规格。')
    return p
def prepare():
    state=baseline.prepare()
    for c in cost:du.control[c]=build(c)
    state['control']=du.control
    return state
def job(t):
    c,k,sc=t
    y=engine(*t);coin=y.source['coinp']
    np.testing.assert_allclose(coin.sum(1),y.source['legs'][:,0],atol=1.e-5,rtol=0)
    q=(c,k,'normal')if k==j1 and sc.startswith('v') else t
    row,paths,tr=locally(prior17.job,engine=lambda *a:y,primary=[None,None],probe=probe)(q)
    row['scenario']=sc
    if tr:
        for l,r in zip(tr,y.trace):l.update(defense=r['defense'],unscaled_v=r['unscaled_v'])
    return row,paths+(coin,np.array([r['vratio']for r in y.trace]),np.array([r['defense']for r in y.trace])),tr
def run():
    root.mkdir(exist_ok=True)
    with du.u.r.catalog_lock(root):
        freeze(root,protocol());print('frozen',digest(root/'protocol.json'),flush=True)
        state=prepare()
        for c in cost:store(root/(c+'_targets.npz'),keys=list(du.control[c]),targets=np.stack(list(du.control[c].values())),dates=du.dates)
        tasks=[(c,k,s)for s in conditions for k in (spec if s=='normal' else probe) for c in cost]
        res=[]
        with ProcessPoolExecutor(5,initializer=boot,initargs=(state,))as pool:
            for i,v in enumerate(pool.map(job,tasks)):
                res.append(v)
                if i%8==0:print(i+1,len(tasks),flush=True)
        rowsave(root,'metrics.csv',[r[0]for r in res])
        rowsave(root,'ledger.csv',[q for r in res for q in r[2]])
        store(root/'paths.npz',dates=du.dates,**{n:np.stack([q[1][i]for q in res])for i,n in enumerate(['nav','cal','gross','legs','reserve','exp','turn','held','intent','coin_turn','coinp','vratio','defense'])})
        finish(root,dict(paths=len(res),forward=0));print(verified(root))
if __name__=='__main__':run()
