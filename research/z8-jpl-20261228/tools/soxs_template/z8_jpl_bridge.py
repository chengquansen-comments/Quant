"""Final structural challenge. Can one carry signal replace three independent intervention clocks?"""
from .z8_jpl_verify import *
Z0=folder('bridge')
P0={}
for i,(kind,cap,age,vote) in enumerate([('spark',1,14,1),('spark',1,10,1),('spark',0,14,1),('spark',0,10,1),
 ('winner',1,14,1),('profit',1,14,1),('credit',0,12,1),('credit',1,12,0),
 ('direct',0,12,1),('direct',1,12,0),('cash',0,14,1),('noV',0,12,0)]):
    P0['JPL'+str(77+i)]=('simpleM','trim',kind,1,age,vote,cap)
def run():
    seal(Z0,'bridge',P0,dict(prior=verified(Y),aim='JPL51与61的双成本回撤低于基准，年化仍落后。固定沿用原有10/12/14仓龄，检查推迟主动减仓和删掉首买上限能否同时补回收益。另删第三仓信号、双核投票。按双成本较低Calmar、实际删减和额外压力覆盖判定，不能反向挑最优年龄。'))
    boot();rows=[]
    for k,spec in P0.items():
        for c in cost:
            y=layer(c,spec);v=y['nav'];d0=y['cal'];f=f'{c}-{k}.npz';store(Z0/f,**y)
            rows.append(dict(key=k,cost=c,file=f))
            print(k,c,round((v[-1]/size)**(365.25/(len(d0)-1))-1,4),round(max(1-d0/np.maximum.accumulate(d0)),5),flush=True)
    rowsave(Z0,'index.csv',rows);finish(Z0,dict(orders=False,forward=0));print(verified(Z0))
if __name__=='__main__':run()

