"""J54 attribution. No additional trading rules. Mark-to-market alignment, no event look-ahead."""
from .z8_j54_run import *
diagpath=root.with_name('z8-j54-breakdown_20261225')
def run():
    diagpath.mkdir(exist_ok=True)
    p=read_json(runpath/'protocol.json')
    p.update(strategy_id='Z8.J54-mark@0.1.0',data_visibility=dict(parent=verified(runpath),code=digest(Path(__file__))),
      scoring='事后分解。按每个共同决策日已见状态分配至下个共同收盘的净损益。库存、在途和恢复延续，分组不等于独立交易效应。分腿按实际成交账本计。等预留现金诊断把两个路径的非加密净现金固定成候选的同一天数值，只替换加密净现金，非独立可执行路径。')
    freeze(diagpath,p)
    z=dict(np.load(runpath/'paths.npz'));ds=z['dates'].tolist()
    ix={(r['cost'],r['key']):i for i,r in enumerate(data(runpath,'metrics'))if r['scenario']=='normal'}
    states=[q for q in data(runpath,'states')if q['n']=='5']
    assert [q['signal']for q in states]==ds[:-1]
    phase=np.array([('再破' if q['fail']=='1' else q['state'] or '窗外')for q in states])
    records=[];parts=[];window=[]
    for k,ref in [*((k,j1)for k in primary),*((k,primary[2])for k in primary[3:])]:
        for c in cost:
            i,j=ix[c,k],ix[c,ref];b,o=z['book'][i],z['book'][j]
            v,w=z['nav'][i],z['nav'][j];changes=np.diff(np.log(v/w))
            st=z['stages'][i]
            assert np.allclose(st[:,3],st[:,4]+st[:,2]-st[:,5],rtol=0,atol=1.e-10)
            np.testing.assert_allclose(st[1:,1]*st[1:,8],z['hold'][i,:-1].sum(1),atol=1.e-6)
            if k==primary[1]:assert max(st[:,4])<1.e-10
            delta=b-o
            coin=z['coinp'][i]-z['coinp'][j]
            np.testing.assert_allclose(delta[:,1],coin.sum(1),atol=1.e-7)
            for tag,l,h in spans:
                base=dict(cost=c,key=k,ref=ref,phase=tag)
                sl=slice(l,h);q=delta[sl]
                raw=1+b[sl,0]/size;counter=raw-q[:,1]/size
                parts.append(dict(**base,relative=np.expm1(changes[sl].sum()),same_other=np.expm1(np.log(raw/counter).sum()),
                    cash=q[:,0].sum(),crypto=q[:,1].sum(),v7=q[:,2].sum(),third=q[:,3].sum(),
                    reserve=q[:,4].mean()/size,turn=q[:,11].sum(),fees=q[:,14].sum(),funding=q[:,15].sum(),
                    **dict(zip(coins,coin[sl].sum(0)))))
                for label in ['金','水','木','土','火','再破','窗外']:
                    ids=np.flatnonzero(phase[sl]==label)+l
                    r=delta[ids,0]
                    records.append(dict(**base,state=label,days=len(ids),exposed=sum(st[ids,3]>1.e-10),
                        cash=r.sum(),crypto=delta[ids,1].sum(),log=changes[ids].sum(),up=r[o[ids,0]>0].sum(),down=r[o[ids,0]<0].sum()))
                for n,tail in product([126,252],[0,1]):
                    start=l+((h-l)%n if tail else 0)
                    for a in range(start,h-n+1,n):
                        seg=slice(a,a+n+1);stats=lambda t:gate.engine.nav_stats(t[seg],ds[seg])
                        m,r=stats(v),stats(w)
                        window.append(dict(**base,n=n,tail=tail,start=ds[a],end=ds[a+n],calmar=m['calmar']-r['calmar'],rel=(1+m['total'])/(1+r['total'])-1,
                            dd=m['drawdown']-r['drawdown'],both=int(m['total']>=r['total'] and m['drawdown']<r['drawdown'])))
    for n,rows in [('phase',records),('parts',parts),('windows',window)]:rowsave(diagpath,n+'.csv',rows)
    finish(diagpath,dict(rows=len(records),forward=0));print(verified(diagpath))
if __name__=='__main__':run()
