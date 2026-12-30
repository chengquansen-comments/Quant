"""MS53–62 admission review. Gate failures and insufficient evidence are retained."""
from .z8_msv_audit import *
from .z8_msv_controls import U
def both(rows,k,field,ref):
    return len(rows)==2 and all(float(v[field])>float(v[ref])+1.e-9 for v in rows)
def pick(rows,**conds):return [v for v in rows if all(v[b]==s for b,s in conds.items())]
def fromboth(p,stem):return [v for c in COST for v in rec(p/f'{stem}-{c}.csv')]
def run():
    for p in [T,Q,E,U]:valid(p)
    lock(Z,'MS53-62-review',[T,Q,E,U],dict(method='以MS02为主对照。压力按固定收盘、实际模拟外提前权益、决策和申报时点分别比较。原生仅比较净值。复核先买、未卖与同分钟成交。三项深验之外的项目缺失按不足处理，无晋升。'),labels)
    tables={}
    def emit(tab0,**v):tables.setdefault(tab0,[]).append(v)
    assess(emit,True)
    focus=picks()
    for c in COST:
        for k in focus:
            for s in ['normal','stuck','half','half3','exOil']:
                x=eng.load(E/f'{s}-{c}-{k}.npz')['arrival']
                swap=x[:,0]>0
                overlap=(x[:,1]+x[:,2])>0
                assert not np.any(overlap&(x[:,3]>0))and not np.any(overlap&~swap)
                emit('order',key=k,cost=c,case=s,swap=sum(swap),unfilled=sum(x[:,1]),early=sum(x[:,2]),tie=sum(x[:,3]),overlap=sum(overlap),
                    peak=max(x[:,4]),overlapPeak=max(x[overlap,4],default=0.),buyPeak=max(x[x[:,7]>1.e-10,4],default=0.),
                    requestPeak=max(x[:,5]),end=max(x[:,6]),hit=sum(x[:,4]>=1.),onBuys=sum((x[:,4]>=1.)&(x[:,7]>1.e-10)))
    windows=rec(Q/'windows.csv');con=rec(Q/'concentration.csv');pbo=rec(Q/'pbo.csv')
    p=pick(pbo,scope='history',phase='full',blocks='8')[0]
    dd=rec(Q/'dsr.csv');raw0=rec(T/'performance.csv');controls=fromboth(U,'matched');events=fromboth(U,'withdraw')
    walk=fromboth(U,'walk')
    tests=rec(T/'pressure.csv')+[{n:str(v)for n,v in r.items()}for r in tables['pressure']]
    for k in centers:
        check={}
        def test(name,b):
            check[name]='不足' if b is None else ('通过' if b else '未通过')
        test('fullCalmar',wins(k,'full'))
        test('preCalmar',wins(k,'pre'));test('postCalmar',wins(k,'post'))
        test('returnDD',all(wins(k,q,True) for q in ['full','pre','post']))
        test('PBO',float(p['pbo'])<=.20)
        vals=pick(dd,scope='history',phase='full',key=k)
        test('DSR',all(float(t['adjusted'])>=.95 for t in vals)if len(vals)==2 else None)
        for w in ['126','252']:
            tab0=pick(windows,key=k,ref='D',phase='full',width=w)
            test('windows'+w,all(int(r['n'])>=4 and int(r['wins'])/int(r['n'])>=.60 for r in tab0) if len(tab0)==4 else None)
        test('postSample',None)
        val=pick(con,key=k,ref='D',group='block')
        test('eventShare',all(float(t['top1'])<=.30 and float(t['top3'])<=.60 for t in val) if all(t['top1']for t in val)else None)
        test('eventCount',None if min(int(q['positive'])for q in val)<5 else True)
        test('neighbors',sum(wins(k+suffix,'full') for suffix in ('a','b'))/2>=.7)
        test('late',both(pick(raw0,key=k,case='single'),k,'cm','refcm'))
        match=pick(controls,key=k,ref='D',phase='full')
        test('equal',both(match,k,'cm','otherCM') if len(match)==2 and all(v['matched']=='1'for v in match)else None)
        q=[t for t in pick(events,key=k,phase='full')if t['case']in ('main1','stress1')]
        test('withdraw',all(float(r['relative'])>0 and float(r['cm'])>float(r['otherCM'])for r in q)if len(q)==4 else None)
        for stage in ['fixed','equity','decision','submission']:
            q=pick(tests,key=k,stage=stage,stress='1.3')
            bad=any(int(t['added'])>0 or (t['case']=='stuck' and int(t['hits'])>0) for t in q)
            test(stage,False if bad else (True if len(q)==12 else None))
        out=pick(walk,ref='D',key='combined')
        test('selector',all(float(v['calmar'])>float(v['otherCM'])for v in out))
        test('forward',None)
        emit('gates',key=k,**check,qualification='否')
    output(Z,tables);done(Z,picks=focus)
if __name__=='__main__':
    try:run()
    except Exception as e:fail(Z,e);raise
