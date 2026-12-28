"""Secondary paired sampling diagnostic. Frozen historical portfolios only."""
from .z8_jla_audit import *
samples9=path9('blocks')
def run():
    seed=610028
    n=2000
    lock9(samples9,'blocks',{k:family9[k] for k in trio},dict(note='事后不确定性诊断，不求新参数，不替代验收。按两个篮子时期分别进行循环区块重抽，再按原顺序拼接。每次相同序号重抽全部策略与两档成本，固定原长度。跨重抽块不重做仓位。只反映样本顺序与重复影响，不能解释为未来盈利概率。',blocks=[63,126,252],pairs=n,seed=seed,metrics=['双成本较低Calmar差','两档分别胜过','两档终值胜过','下限差分位数']),[auditdir,*archives,*map(single9,trio)])
    names=[parent,*trio];r=np.empty((len(names),2,1300))
    for i,k in enumerate(names):
        for j,c in enumerate(cost):r[i,j]=np.diff(np.log(view9(c,k)['nav']))
    def metrics(v):
        cumulative=np.cumsum(v,axis=-1)
        dd=-np.expm1(np.min(cumulative-np.maximum(0.,np.maximum.accumulate(cumulative,axis=-1)),axis=-1))
        assert np.min(dd)>0
        g=np.expm1(cumulative[...,-1]*365.25/1891.)
        return g/dd,g
    ref=metrics(r)[0]
    for i,k in enumerate(names):
        for j,c in enumerate(cost):
            m=next(q for q in data(auditdir,'metrics')if q['key']==k and q['ref']==parent and q['phase']=='all'and q['case']=='normal'and q['cost']==c)
            assert abs(float(m['calmar'])-ref[i,j])<1e-8
    rows=[];rng=np.random.default_rng(seed)
    for width in (63,126,252):
        obs=[];returns=[]
        for start in range(0,n,50):
            def draw(l,h):
                length=h-l
                offsets=rng.integers(length,size=(50,(length+width-1)//width,1))
                return l+((offsets+np.arange(width))%length).reshape(50,-1)[:,:length]
            ix=np.c_[draw(0,982),draw(982,1300)]
            cal,ret=metrics(r[:,:,ix]);obs.append(cal);returns.append(ret)
        vals=np.concatenate(obs,axis=2);g=np.concatenate(returns,axis=2)
        store(samples9/f'block-{width}.npz',keys=np.array(names),calmar=vals,cagr=g)
        for i,k in enumerate(names[1:],1):
            delta=vals[i].min(0)-vals[0].min(0)
            lo,mid,hi=np.quantile(delta,[.025,.50,.975])
            rows.append(dict(key=k,length=width,n=n,raw=ref[i].min()-ref[0].min(),floorWin=np.mean(delta>0),dualWin=np.mean((vals[i]>vals[0]).all(0)),terminalWin=np.mean((g[i]>g[0]).all(0)),low=lo,median=mid,high=hi))
    rowsave(samples9,'sensitivity.csv',rows)
    finish(samples9,dict(orders=False,forward=0));print(verified(samples9))
if __name__=='__main__':
    try:run()
    except Exception as e:record_failure(samples9,e);raise

