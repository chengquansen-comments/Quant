"""JV01-up: paired transfer-interval withdrawals on a continuous execution ledger."""
from .z8_jv_run import *
previous=root.with_name('z8-jv-transfer_20261226')
omitpath=root.with_name('z8-jv-transfer-r2_20261226')
def run():
    write_frozen(previous/'annotation.json',dict(source=verified(previous),error='首版调拨撤回表share展示列指向下行90%行。撤回引擎按上行100%策略ID运行，净值无误。采用r2按ID索引并核对每条净值。'))
    omitpath.mkdir(exist_ok=True)
    p=read_json(runpath/'protocol.json');k=primary[1]
    signals=data(inp,'transfers');ds=feeds29()
    def switches(c,side):return [ds.index(r['day'])for r in signals if r['cost']==c and r['side']==side and r['mix']in ('0','100')]
    starts=switches('main','std')
    assert all(switches(c,side)==starts for c,side in product(cost,['up','std']))
    periods=list(zip(starts,starts[1:]+[len(ds)-1]))
    p.update(strategy_id='Z8.JV01-transfer',variants={f'Z8.JV01-up-omit{i+1}@0.1.0':[ds[l],ds[h]]for i,(l,h)in enumerate(periods)},
      data_visibility=dict(previous=verified(previous),note=digest(previous/'annotation.json'),replay=verified(runpath),input=verified(inp),script=digest(Path(__file__))),
      scoring='事后归因。上行与原版日期一致，按五个实际执行日到下一执行日前的完整区间，逐次撤回该段信号并重放。沿用J01同段完整目标与参考可用空间，实际库存连续，不在边界强制重置。不是重新选择交易日。')
    freeze(omitpath,p)
    z=dict(np.load(runpath/'paths.npz'));ix={(r['cost'],r['key']):i for i,r in enumerate(data(runpath,'metrics'))if r['scenario']=='normal'}
    boot(state());rows=[];nav=[]
    for c in cost:
        ref=z['nav'][ix[c,j1]];orig=z['nav'][ix[c,k]]
        a=arrays(c)
        for i,(l,h)in enumerate(periods):
            y=engine(c,k,schedule={l:j1,h:k})
            nav.append(y.nav)
            np.testing.assert_allclose(y.nav[:l+1],orig[:l+1],rtol=1.e-12)
            q=gate.engine.nav_stats(y.nav,ds)
            rows.append(dict(cost=c,key=k,first=ds[l],until=ds[h],share=a['share'][allkeys.index(k),l,0],base=a['share'][0,l,0],
              period=(orig[h]/orig[l])/(ref[h]/ref[l])-1,after=y.nav[-1]/ref[-1]-1,delta=orig[-1]/y.nav[-1]-1,after_calmar=q['calmar'],dd=max(1-y.calendar/np.maximum.accumulate(y.calendar))))
    with np.load(previous/'interval.npz')as old:np.testing.assert_array_equal(old['nav'],np.stack(nav))
    for q in rows:
        act=next(t for t in signals if t['cost']==q['cost'] and t['day']==q['first'] and t['side']=='up' and t['mix']=='100')
        assert abs(float(act['actual'])-q['share'])<1.e-10
    rowsave(omitpath,'interval.csv',rows);store(omitpath/'interval.npz',dates=ds,nav=np.stack(nav))
    finish(omitpath,dict(count=len(rows),forward=0));print(verified(omitpath))
if __name__=='__main__':run()
