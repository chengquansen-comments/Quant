"""Conditional observations at the first break-even crossing. All signals end at that close."""
from .z8_j37_repair import *
rel=path.with_name('z8-j37-links_20261225')
def run():
    rel.mkdir(exist_ok=True)
    p=read_json(follow/'protocol.json')
    p.update(strategy_id='Z8.J37-links',variants=['Z8.J37-relations@0.1.0'],
        data_visibility=dict(parent=verified(follow),book=verified(root),script=digest(Path(__file__))),
        scoring='看到盈转亏两侧数量后追加描述。木取当期本币10、21、42期净合约趋势符号，主观察为原21期。火退取当期许可名义权重较上次下降，不用下一次成交。交叉四类均报告。分层少于5次或去最大收益后翻转则不推断。分组不是信号选优。')
    freeze(rel,p)
    idx=inputs();ds,X,_=panel0();series0=data(follow,'cases')
    rows=[];summary=[]
    for c in cost:
        sig=sample(c,idx);target=sig['target']
        for r in series0:
            if r['cost']!=c or not r['failure']:continue
            j=coins.index(r['asset']);i=ds.index(r['failure']);l=ds.index(r['start'])
            assert i>l
            for n in [10,21,42]:
                if i<n:continue
                m=indicators(X[:i],n)[-1,j]
                assert np.isclose(m,indicators(X,n)[i,j])
                d=target[i,j]-target[i-1,j]
                rows.append(dict(cost=c,asset=r['asset'],number=r['number'],day=ds[i],phase='pre'if i<982 else 'post',n=n,trend=m,weak=int(m<=0),target_delta=d,cut=int(d< -1.e-10),
                    risk=sig['risk'][i],mark=float(r['mark']),net=float(r['net']),after=float(r['recovery']),won=int(r['won']),again=int(r['again'])))
        for n,ph,a,b in product([10,21,42],['all','pre','post'],[0,1],[0,1]):
            rs=[r for r in rows if r['cost']==c and r['n']==n and r['cut']==b and r['weak']==a and (ph=='all'or r['phase']==ph)]
            amount=np.array([r['after']for r in rs])
            summary.append(dict(cost=c,phase=ph,n=n,weak=a,cut=b,count=len(rs),distinct_days=len(set(r['day']for r in rs)),wins=sum(r['won']for r in rs),again=sum(r['again']for r in rs),median=np.median(amount)if len(rs)else None,after=amount.sum(),ex_best=amount.sum()-max([0,*amount]),ex_worst=amount.sum()-min([0,*amount])))
    rowsave(rel,'states.csv',rows);rowsave(rel,'groups.csv',summary)
    finish(rel,dict(events=len(rows),forward=0));print(verified(rel))
if __name__=='__main__':run()
