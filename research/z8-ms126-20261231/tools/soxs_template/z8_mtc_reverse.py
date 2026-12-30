"""Sensitivity only. Withdraw original third allocation in the strongest calendar blocks."""
from .z8_mtc_proof_r1 import *
Q=Y/'04-reverse'
def select(k):
    b=pairs[k];out={}
    for c in COST:
        d=np.diff(np.log(view(c,b)['nav']/view(c,k)['nav']))
        positive=sorted([tuple(part)for part in blocks if d[slice(*part)].sum()>1.e-10],key=lambda p:-d[slice(*p)].sum())
        for n in [1,3]:
            if len(positive)>=n:out[c+str(n)]=sorted(positive[:n])
    return out
def worker(c):
    rows=[]
    for k,b in pairs.items():
        cache={}
        for tag,parts in select(k).items():
            on=np.zeros(N,bool)
            for l,r in parts:on[l:r]=True
            token=on.tobytes()
            if token not in cache:
                v=rebuild(c,k,switch=on)[0]
                np.testing.assert_allclose(v['nav'][:parts[0][0]+1],view(c,b)['nav'][:parts[0][0]+1],rtol=1.e-10,atol=1.e-10)
                file=f'{k}-{c}-{tag}.npz';h.store(Q/file,**v);cache[token]=file,v
            file,v=cache[token];ref=view(c,k)
            rows.append(dict(key=b,ref=k,cost=c,case=tag,file=file,**compare(v,ref,'full')))
        print('reverse',k,c,flush=True)
    tab(Q/f'without-{c}.csv',rows)
def run():
    valid(P)
    seal(Q,'MS119-120-reverse',[P,PLAN],dict(mapping={k:select(k)for k in central},method='在相同14段上看过集中度后追加的双向反证。按三仓相对两仓的主档或压力档贡献选择对应区间，关闭第三仓目标、保留未平旧仓对资金的占用，区间后重新参与。只作历史诊断，不作新规则。'),names)
    try:
        with ProcessPoolExecutor(2)as ex:list(ex.map(worker,COST))
        done(Q,posthoc=True)
    except Exception as exc:fail(Q,exc);raise
if __name__=='__main__':run()
