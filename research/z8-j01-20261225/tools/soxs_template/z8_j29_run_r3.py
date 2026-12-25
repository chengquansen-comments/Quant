"""Frozen continuous J28/29 replay including alternative basket tests."""
from .z8_j29_inputs_r2 import *
from . import z8_j29_inputs_r2 as rule29
failed2=root
root=home.with_name('z8-j28-29r3_20261225')
alt=root.with_name('z8-j28-29r3-two_20261225')
native_dir=root.with_name('z8-j28-29r3-native_20261225')
def note():
    jm.write_frozen(failed2/'failed_run.json',dict(strategy_id='Z8.J28-J29-r2',protocol_sha256=digest(failed2/'protocol.json'),error='完整账本对照索引的成本、策略顺序错误。修正字段顺序，沿用同一规则和所有测试。'))
def protocol():
    note()
    failed=root.with_name('z8-j28-29_20261225')
    jm.write_frozen(failed/'failed_run.json',dict(strategy_id='Z8.J28-J29',protocol_sha256=digest(failed/'protocol.json'),error='建仓前断言把V7的SOXS有符号空头当作非法负权重。改为仅检验加密非负且其他六腿严格不变，策略公式及判据不变。'))
    p=read_json(old24.root/'protocol.json')
    for f,h in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==h,f
    for n,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/n)==h
    p.update(strategy_id='Z8.J28-J29-r3',baseline=j1,controls=refs,variants=settings,
        data_visibility=dict(previous=digest(failed2/'failed_run.json'),prior=digest(failed/'failed_run.json'),parent={q.name:verified(q)for q in (home,old24.root,old24.history,j27,match26,basket)},code={**p['data_visibility']['code'],**{Path(f).name:digest(Path(f)) for f in [__file__,rule29.__file__,guard24.__file__]}}),
        scoring='双成本完整组合、同窗和等平均总敞口。正式替换要求年化不降且日历最大回撤下降5点或年化增20点且回撤不升；各自相对J01与J25独立评级。按两档较低共同Calmar排名。沿用z2-robustness@1.0.0，每项门槛全报。无保险豁免，历史已见，独立前瞻零。')
    p['parameters']=dict(primary=primary,neighbors=neighbors,conditions=conditions,events=groups(),support=support29(),limits=gate.LIMITS,
        hypothesis='前期SOL上涨期间J25压仓的机会成本超过保护。J28用相对ETH趋势连续保留，J29用SOL自身正收益对下行风险的补偿连续保留。若只改善单次行情、等敞口失效或丢掉后段收益，则不替换。',
        rules='保持J25原63共同日SOL与ETH下行风险差产生的应减比例，上限50%。J28取过去n期SOL相对ETH的含资金费对数收益之和除以其平方和的平方根；J29取SOL自身对数收益之和除以下行部分平方和的平方根。正部经tanh映射为免减比例。应减比例乘剩余比例，继承首次5点、连续10点、恢复5点。n中心63，邻档42/84，历史不足不豁免。时间、原有义务及释放现金沿用J25，不引入HYPE日期信号。历史接口与诊断状态分离。',
        evaluation='全1300期，按2025-09-05收盘划分982/318，含HYPE与虚拟双币同窗，主压与延迟、薄成交、穿价5基点、减半成交和轮换积压。13段逐一撤销，前一前三双成本交叉回放，按年撤销、5篮子替换、同预留现金、原生94期四种规模。时序扩展与滚动504期，每126期隔一共同日于J01/J25与两主规格重选。全族及局部6/8块PBO，DSR。')
    return p
def prepare():
    state=baseline.prepare()
    for c in cost:
        du.control[c]=controls(c,du.control[c]['dyn25'])
        np.testing.assert_array_equal(du.control[c][j25],readw(old24.root,c,j25))
    state['control']=du.control
    return state
def job(t,two=False):
    c,k,sc=t
    y=engine(*t);coin=y.source['coinp']
    np.testing.assert_allclose(coin.sum(1),y.source['legs'][:,0],atol=1.e-5,rtol=0)
    row,paths,tr=locally(prior17.job,engine=lambda *a:y,primary=[None,None],probe=probe,j1='ignore')(t)
    if k in refs:
        f=basket if two else old24.root
        ix=next(i for i,q in enumerate(data(f,'metrics'))if(q['cost'],q['key'],q['scenario'])==t)
        with np.load(f/'paths.npz')as z:
            np.testing.assert_array_equal(z['nav'][ix],paths[0]);np.testing.assert_array_equal(z['cal'][ix],paths[1])
    return row,paths+(coin,np.array([r['vratio']for r in y.trace]),np.array([r['defense']for r in y.trace])),tr
def altjob(t):return job(t,True)
def two():
    alt.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json');p.update(strategy_id='Z8.J28-J29-two',data_visibility=dict(source=verified(root),dual=verified(basket),code=digest(Path(__file__))))
    freeze(alt,p);state=prepare()
    for c in cost:
        with np.load(basket/(c+'_two.npz'))as z:
            set_two(c,z);du.control[c]=controls(c,z['dyn25'])
    tasks=[(c,k,t)for k in spec for c in cost for t in (['normal','delay']if k in probe else ['normal'])]
    res=[]
    with ProcessPoolExecutor(4,initializer=boot,initargs=(state,))as pool:
        for t,v in zip(tasks,pool.map(altjob,tasks)):
            assert not v[1][7][:,3].any()
            res.append(v)
    rowsave(alt,'metrics.csv',[r[0]for r in res])
    store(alt/'paths.npz',dates=du.dates,**{n:np.stack([q[1][i]for q in res])for i,n in enumerate(['nav','cal','gross','legs','reserve','exp','turn','held','intent','coin_turn','coinp'])})
    finish(alt,dict(paths=len(res),forward=0));print(verified(alt))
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
if __name__=='__main__':
    import sys
    two() if 'two' in sys.argv else run()
