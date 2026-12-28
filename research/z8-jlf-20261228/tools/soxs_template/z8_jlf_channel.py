"""Second wave. Explain crypto-only improvement without reselecting the original primary."""
from .z8_jlf_repair import *
B=path6('channel')
watch6=['JLS62-C','JLS63-C']
def c6(k,**kw):return models[k]|dict(scope='C')|kw
channel={
 'JLS62-C0':c6('JLS61-None'),
 'JLS62-C10':c6('JLS62',h=10),'JLS62-C14':c6('JLS62',h=14),
 'JLS62-C125':c6('JLS62',depth=.125),'JLS62-C375':c6('JLS62',depth=.375),
 'JLS62-CQuiet':c6('JLS62-New'),
 'JLS63-C05':c6('JLS63',power=.5),'JLS63-C2':c6('JLS63',power=2.),
 'JLS63-C125':c6('JLS63',depth=.125),'JLS63-C375':c6('JLS63',depth=.375),
 'JLS64-Shared':models['JLS64']|dict(lo=.4),
 'JLS64-T40':models['JLS64-Third']|dict(lo=.4)}
near6=neighbors|{'JLS62-C':['JLS62-C10','JLS62-C14','JLS62-C125','JLS62-C375'],'JLS63-C':['JLS63-C05','JLS63-C2','JLS63-C125','JLS63-C375']}
supplement=dict(test=watch6,reason='在原试验结束后看到加密单项的两档较低Calmar提升，但主成本未胜。单列事后审查，不提高准入、不追认首轮通过。沿用中心两侧和折扣原邻域，另与只把加密仓龄去掉的C0比较。保留投票、V7时钟、风险限额与整个第三仓机制。64在第三仓有留存时未触发，补同一0.4到0.8连续区间，仅作覆盖敏感性。',neighbors=near6,criteria=common6)
def more():
    lock6(B,'channel',channel,supplement,[*blocks6,attr,repair,stopdir,D5])
    boot();q=[]
    for k,v in channel.items():
        for c in cost:q.append(saveone(B,k,c,'normal',play6(c,v)))
    rowsave(B,'index.csv',q);finish(B,dict(orders=False,forward=0));print(verified(B))
def annotate(f,k,m,x,links):
    lock6(f,k,m,x|dict(secondary=supplement),links+blocks6+[repair])
if __name__=='__main__':
    k=sys.argv[1]
    if k=='new':
        try:more()
        except Exception as exc:record_failure(B,exc);raise
    else:
        assert k in watch6
        d.locally(rert,lock6=annotate)(k)
        d.locally(omit6,lock6=annotate)(k)

