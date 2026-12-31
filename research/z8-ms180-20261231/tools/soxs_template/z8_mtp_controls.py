"""Matched development-clock control in the six original execution scenarios."""
from .z8_mtp_select import *
refStress=home/'01b-controls'
def prefit(c):
    def risk(k,s):
        with np.load(path0(c,k,s))as f:
            q=f['nav'][:train+1]
            return np.std(np.diff(q)/q[:-1],ddof=1)
    target=risk(B,1.075)
    pairs=[(abs(risk(P,s)/target-1.),s) for s in beta]
    return (pairs[0]if pairs[0][0]<=.005 else min(pairs))[1]
def run():
    if check(refStress):return
    assert check(plan)and all(prefit(c)==1.065 for c in costs)
    meta={path0(c,k,s).name:digest(path0(c,k,s))for c in costs for k in [B,P]for s in (beta if k==P else beta[:1])}
    freeze(refStress,'176-control',[plan,parentDir,refdir],dict(selected=P,training=train,values=meta,scenes=stages,scale=1.065))
    try:
        for c in costs:
            for sc in stages:
                x,t,m=branch(c,P,1.065,sc)
                if sc=='normal':compare_path(x,bank(c,P,1.065))
                persist(refStress,c,P,sc,x,t,m)
                print('control',c,sc,flush=True)
        end(refStress,'仅锁定开发窗母版，倍率选择与主程序核对。',selected=P)
    except Exception as e:failed(refStress,e);raise
if __name__=='__main__':run()
