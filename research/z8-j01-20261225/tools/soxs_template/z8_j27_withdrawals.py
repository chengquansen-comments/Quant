"""J27. Preserve all decisions and inventory except a single original J25 cut episode."""
from .z8_j24_run import *
from . import z8_j24_run as old24,z8_j24_checks as checks24,z8_j24_math as guard24
j25=old24.primary[-1]
eventsdir=root.with_name('z8-j27-withdrawals_20261225')
def segments(a):
    return np.flatnonzero(np.diff(np.r_[0,a*1,0])).reshape(-1,2).tolist()
def episodes(c):
    q=readw(root,c,'dyn25');w=readw(root,c,j25)
    mask=w[:-1,2]<q[:-1,2]-1.e-10
    return segments(mask)
def job(entry):
    c,l,h=entry
    y=engine(c,j25,schedule={l:j1,h:j25})
    return y.nav,y.source['coinp'][:,2],y.turn
def run():
    eventsdir.mkdir(exist_ok=True)
    plans=[(c,l,h) for c in cost for l,h in episodes(c)]
    p=read_json(root/'protocol.json')
    for f,v in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==v
    for f,v in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/f)==v
    p.update(strategy_id='Z8.J27-withdrawals',baseline=j1,controls=[j1,j25],
        variants={f'Z8.J27-{c}-{l}-{h}@0.1.0':(c,l,h) for c,l,h in plans},
        parameters=dict(split=982,events=plans,rule='严格按J25和J01的SOL原目标差大于1e-10连续分组，包括恢复过程，跨界全期只计一次，分段按入篮日切片。所有事件事后撤回，不重新选择入场。'),
        scoring='逐次从相同先前状态重放，在一组目标区间暂时切回J01，其余按原J25重新成交直至样本末。主比较为撤回单组到下一组开始前或期末的相对净终值，另列撤回至触发结束和最终终值。正贡献次数除全部，平均盈利除平均亏损绝对值。另用两条完整连续路径按决策区间无重叠拆分，报告实际SOL净损益对数贡献、上涨机会成本和交易摩擦。已见历史，无选优。',
        data_visibility=dict(parent=verified(root),code={q.name:digest(q) for q in [Path(__file__),Path(guard24.__file__),Path(checks24.__file__)]}))
    freeze(eventsdir,p);print('frozen',len(plans),flush=True)
    st0=checks24.cached();ds=du.dates
    with np.load(root/'paths.npz')as z:
        meta=data(root,'metrics')
        expected={c:z['nav'][next(i for i,r in enumerate(meta)if (r['cost'],r['key'],r['scenario'])==(c,j25,'normal'))]for c in cost}
    results=[]
    with ProcessPoolExecutor(5,initializer=boot,initargs=(st0,))as pool:
        for i,v in enumerate(pool.map(job,plans)):
            c,l,h=plans[i]
            np.testing.assert_array_equal(v[0][:l+1],expected[c][:l+1])
            results.append(v)
            if i%10==0:print(i+1,len(plans),flush=True)
    store(eventsdir/'withdrawals.npz',dates=ds,nav=np.stack([v[0] for v in results]),sol=np.stack([v[1]for v in results]),turn=np.stack([v[2]for v in results]))
    rowsave(eventsdir,'episodes.csv',[dict(index=i,cost=c,start=l,stop=h,signal=ds[l],settle=ds[h])for i,(c,l,h)in enumerate(plans)])
    finish(eventsdir,dict(paths=len(plans),forward=0));print(verified(eventsdir))
if __name__=='__main__':run()
