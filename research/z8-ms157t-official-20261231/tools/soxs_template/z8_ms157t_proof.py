"""Read-only parity replay of the existing Z8.MS157T, not a selection run."""
from .z8_jlr96_official import REG, digest, check, write_frozen
from concurrent.futures import ProcessPoolExecutor
PROOF=REG/'ms157t-v0.1.0'/'parity.json'
ID='Z8.MS157T@0.1.0'

def verify_cost(cost):
    import numpy as np
    from . import z8_mtk_solo as p
    check(p.diag('157T')==ID and p.single==p.Rule(attack='two',compact=True),'策略规则不符')
    u,orders,gears,trades=p.build.inside(cost,[p.single]*1300,'normal')
    saved=p.sleeve(p.staged,cost,'157T')
    for name in saved:np.testing.assert_array_equal(u[name],saved[name])
    x,_,m=p.execute_book(cost,'157T',p.single,u,scale=1.075,minute=True)
    path=p.file(p.staged,cost,'157T','raw')
    minutes=p.staged/f'{cost}-157T-raw-minutes.npz'
    old=p.load(path)
    for name in old:np.testing.assert_array_equal(x[name],old[name],err_msg=name)
    for name,a in p.load(minutes).items():np.testing.assert_array_equal(m[name],a,err_msg=name)
    check(len(x['nav'])==1410 and len(x['goal'])==1300 and sum(t['changed']for t in gears[:-1])==42,'非冻结路径')
    return dict(cost=cost,n=1409,decisions=1300,changed=42,scale=1.075,fields=sorted(old),full=digest(path),minute=digest(minutes))
def replay():
    check(__debug__,'禁止关闭断言')
    with ProcessPoolExecutor(2) as pool:tests=list(pool.map(verify_cost,['main','stress']))
    PROOF.parent.mkdir(exist_ok=True,parents=True)
    write_frozen(PROOF,dict(strategy=ID,history_only=True,through='2026-12-10',parity=tests))
if __name__=='__main__':replay()
