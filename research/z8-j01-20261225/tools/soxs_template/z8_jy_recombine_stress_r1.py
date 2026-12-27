"""Resume sealed stress runs. Verify missing JX109 sell-half comparison against its fixed JY13 archive."""
from .z8_jy_recombine_stress import *
S3=loc28('stress-r1')
def ctrl(c,x,case):
    if case!='half':return controller28(c,x,case)
    def get(k,c,s):
        assert k==guard.j109 and s=='half'
        return dict(np.load(prev.T/f'half-{c}-X109.npz'))
    checker=lru_cache(2)(d.locally(guard.reference.__wrapped__,prior=get))
    class Control(guard.Control):
        __init__=d.locally(guard.Control.__init__,reference=checker)
    return d.locally(controller28,guard=SimpleNamespace(**(vars(guard)|dict(Control=Control))))(c,x,case)
def run():
    cases=['delay','half','stuck']
    start(S3,'stress-r1',dict(parent=verified(P),prior=digest(S/'protocol.json'),alternative=verified(prev.T),cases=cases,first='原试验X109的半量没有在JX135目录存档，改用同口径JY13历史档核对。沿用已有独立检验通过的完整情景，检查逐期损益再收录。'))
    boot();rows=[]
    fn=d.locally(override,build=d.locally(build,controller28=ctrl))
    for s,k,c in product(cases,keyset,cost):
        f=f'{s}-{c}-{k}.npz'
        if (S/f).exists():
            x=dict(np.load(S/f));np.testing.assert_allclose(x['book'][:,0]/size,np.diff(x['nav'])/x['nav'][:-1],atol=1.e-9)
        else:x=fn(c,k,s)
        store(S3/f,**{n:v for n,v in x.items()if n in ('nav','cal','book','peak','core','goal','prior','third','trace','ages','assets','trigger')})
        rows.append(dict(cost=c,key=k,case=s,file=f))
        if c=='stress':print(k,s,flush=True)
    rowsave(S3,'index.csv',rows);finish(S3,dict(paths=len(rows),orders=False,forward=0));print(verified(S3))
if __name__=='__main__':run()
