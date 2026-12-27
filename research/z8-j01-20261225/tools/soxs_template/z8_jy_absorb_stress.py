"""JY23-27. Stress, matched cash paths and rolling deployment."""
from .z8_jy_absorb_native import *
SX=jy('execution')
mainm=['all','cash','stage','wait','buffer','phase','energy']
def run():
    import sys
    more='--fills'in sys.argv;folder=SX if more else H
    tests=['half','stuck','half3','block3']if more else ['single','trulyNoBNO']
    opts=['stage','wait','buffer','phase','energy']if more else modes23
    start23(folder,'stress'if not more else 'fills',dict(extra='全家族主要结构比较单次平移和从开账剔除BNO，半量和阻塞用于5个新主方案。即时退还、原J01在执行情景复用JY16既有档案。第三仓半量或卖出阻塞的首次价格约束按JX109原次序，旧仓成交前不复用。',run=tests))
    boot();rows=[]
    for mode in tests:
        for s,k,c in product(opts,parents,cost):
            x=replay23(c,k,s,mode);check23(c,k,s,x,mode)
            name=f'{mode}-{c}-{k}-{s}.npz'
            store(folder/name,**{n:x[n]for n in ['nav','cal','book','trace','receipt','peak','inv','asset']})
            rows.append(dict(case=mode,cost=c,key=k,mode=s,file=name))
            if c=='stress':print(mode,k,s,flush=True)
    rowsave(folder,'index.csv',rows);finish(folder,dict(orders=False,forward=0,paths=len(rows)));print(verified(folder))
if __name__=='__main__':run()
