"""J31 capacity sensitivity only. Keep risk caps; remove only already-crossed volume rationing or reduce minimum increments."""
from .z8_j30_robust import *
diag=root.with_name('z8-j31-capacity_20261225')
def job31(v):
    size,c,k,t=v
    y=run_engine(c,k,size,t)
    q=diagnostics(y,c,size)
    return q['nav'],q['cal'],q['book'][:,0],q['order'].sum((1,2)),q['hold'][:,:,2:5].sum(1)
def run():
    diag.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J31-capacity',variants={k+'-'+t:[k,t]for k in mains for t in ['depth_free','fine_lot']},
      data_visibility=dict(source=verified(root),code=digest(Path(__file__))),scoring='7.5万的两项执行拆分扩展到另外五种规模，事后流动性归因。分别取消已经穿价的数量限制和缩小数量步长100倍并取消最小名义。风险上限不动，不视为可执行策略或选优。')
    freeze(diag,p)
    tasks=[v for v in product(sizes,cost,mains,['depth_free','fine_lot'])if v[0]!=75000]
    result=[]
    with ProcessPoolExecutor(5,initializer=boot,initargs=(prepare(),))as pool:
        for i,q in enumerate(pool.map(job31,tasks)):
            result.append(q)
            if i%15==0:print(i+1,len(tasks),flush=True)
    rowsave(diag,'index.csv',[dict(size=s,cost=c,key=k,scenario=t)for s,c,k,t in tasks])
    store(diag/'sensitivity.npz',**{name:np.stack([t[i]for t in result])for i,name in enumerate(['nav','cal','cash','order','inventory'])})
    finish(diag,dict(paths=len(tasks),forward=0));print(verified(diag))
if __name__=='__main__':run()
