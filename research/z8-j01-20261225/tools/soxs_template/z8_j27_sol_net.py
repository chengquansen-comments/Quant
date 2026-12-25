"""Direct SOL net attribution of each leave-one-out counterfactual at the same event clock."""
from .z8_j26_state import *
detail=root.with_name('z8-j27-sol-net_20261225')
def run():
    detail.mkdir(exist_ok=True)
    p=read_json(j27/'protocol.json')
    p.update(strategy_id='Z8.J27-net',data_visibility=dict(source=verified(j27),replayed=verified(eventsdir),code=digest(Path(__file__))),
       scoring='以逐次撤回为对照，分别比较每笔从触发到下一笔前的每日SOL净损益，均除以自身该段起始权益。亏损减少计避损，正收益减少计错失，额外亏损和多获上涨另列。按事件平均或累计百分点，不作为复合回报率。两条路径的复利、库存及费用均保留；不假设各次撤回可相乘。')
    freeze(detail,p)
    ix,z=load(root);ds=z['dates'].tolist()
    with np.load(eventsdir/'withdrawals.npz')as a:nav=a['nav'];sol=a['sol']
    r=data(eventsdir,'episodes');out=[];summary=[]
    for t in data(j27,'details'):
        c=t['cost'];i=ix[j25,c,'normal'];j=next(int(q['index'])for q in r if q['cost']==c and q['signal']==t['trigger'])
        l,h=[ds.index(t[x])for x in ('signal','settle')]
        def parts(x,y):
            neg=np.maximum(-y,0)-np.maximum(-x,0);pos=y.clip(0)-x.clip(0)
            return [neg.clip(0).sum(),pos.clip(0).sum(),(-neg).clip(0).sum(),(-pos).clip(0).sum()]
        left=z['coinp'][i,l:h,2]/z['nav'][i,l];right=sol[j,l:h]/nav[j,l]
        saved,missed,worse,bonus=parts(left,right)
        delta=saved-missed-worse+bonus
        assert abs(delta-(left-right).sum())<1.e-9
        g=nav[j,h]/nav[j,l]
        pair=z['nav'][i,h]/z['nav'][i,l]-g
        assert abs(pair/g-float(t['isolated']))<1.e-10
        out.append(dict(**t,avoided=saved,missed=missed,extra_loss=worse,extra_gain=bonus,sol_delta=delta,other=pair-delta,combo_delta=pair,
             win=int(float(t['isolated'])>1.e-12),counterfactual_index=j))
    for c,ph in product(cost,['all','pre','post']):
        q=[r for r in out if r['cost']==c and r['phase']==ph]
        v=np.array([float(x['isolated'])for x in q])
        active=np.sum(abs(v)>1.e-12)
        target=np.array([float(r['mean_freed'])for r in q])
        best=np.sort(v[v>0])[::-1]
        summary.append(dict(cost=c,phase=ph,events=len(q),nonzero=active,nonzero_rate=sum(v>1.e-12)/active,
             weighted_freed=np.average(target,weights=[int(x['cut_days'])for x in q]),
             **{k:sum(v[k]for v in q)for k in ['avoided','missed','extra_loss','extra_gain','sol_delta','other','combo_delta']},
             top3=best[:3].sum()/best.sum(),without_best=sum(v)-max(v),without_worst=sum(v)-min(v)))
    rowsave(detail,'episodes.csv',out);rowsave(detail,'totals.csv',summary)
    finish(detail,dict(records=len(out),forward=0));print(verified(detail))
if __name__=='__main__':run()
