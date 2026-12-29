"""Counterfactual execution, same approved nomination, independent daily matching."""
from .z8_mx_run_r1 import *
from concurrent.futures import ProcessPoolExecutor
Z=HOME/'04-execution'
targets=['07','10','05','11','12']
def one(c):
    boot()
    for s in cases:
        ref={}
        for k in targets:
            save=Z/f'{s}-{c}-{k}.npz'
            if save.exists():continue
            crypto,v,t=spec[k]
            if crypto=='clip' and s!='native' and (v,t)not in ref:
                ref[v,t]=engine(c,s,None,inp(c)['base'],leg(c,v),[t]*1301,['base']*1301,None)
            z=post(c,k,s,shadow=ref.get((v,t)))
            assert len(z['nav'])==(95 if s=='native' else 1301)
            store(save,**z)
            print(c,s,k,time.strftime('%H:%M:%S'),flush=True)
def task():
    checkcodes(P)
    seal(Z,'execution','重点07和当期较低Calmar最高10，还原05、11、12。用可比的1300期原执行窗口重放额外延一期、减仓半量、换仓阻塞、第三仓半量、去布油，另列94期原生。前109期无逐笔底座，不把正常代理补进压力期。',[P,U])
    with ProcessPoolExecutor(2)as pool:list(pool.map(one,COST))
    sealend(Z,paths=len(cases)*len(COST)*len(targets))
if __name__=='__main__':
    try:task()
    except Exception as e:fail(Z,e);raise
