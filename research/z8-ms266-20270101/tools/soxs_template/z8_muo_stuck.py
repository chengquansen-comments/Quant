"""Mark the largest stress differentials observed after lock. This is attribution only."""
from .z8_muo_fit import *
out=home/'16-stuck'
def run():
    if sealed(out):return
    assert sealed(pressC)
    freeze(out,[pressC],dict(goal='事后观察。按换仓阻塞主成本原倍率下 MS267C 对正式版的单期对数差从小到大，取前三个最差时段。对齐常规与同一阻塞环境、双成本及首档与正式版，不选参数。'))
    try:
        tab=[];events=[]
        for sc in ('normal','stuck'):
            for c in costs:
                x={k:load(fp(pressC,c,k,sc+'-raw'))for k in subjects}
                if not events:
                    y=[load(fp(pressC,'main',k,'stuck-raw'))['nav']for k in [F,B]]
                    v=np.diff(np.log(y[0]/y[1]))
                    events=list(map(int,cut+np.argsort(v[cut:])[:3]))
                for j0 in events:
                    i=j0-cut
                    for k,w in x.items():
                        diff=(w['rows'][j0,:3]-x[B]['rows'][j0,:3])*S
                        row=dict(case=sc,cost=c,decision=dates[j0],close=dates[j0+1],key=k,relative=w['nav'][j0+1]/w['nav'][j0]/(x[B]['nav'][j0+1]/x[B]['nav'][j0])-1.,cryptoDelta=diff[0],semiDelta=diff[1],thirdDelta=diff[2],pressure=w['pressure'][i])
                        for field in ('goal','core'):
                            row.update({field+sym:v for sym,v in zip(['BTC','ETH','SOL','HYPE','SOXS','SOXL','SPY'],w[field][i])})
                        tab.append(row)
        csvout(out,'events',tab);end(out,dates=[dates[j]for j in events],postHoc=True)
    except Exception:fail(out);raise
if __name__=='__main__':run()
