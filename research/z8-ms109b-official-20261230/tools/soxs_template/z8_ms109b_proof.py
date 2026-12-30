"""Reconcile the designated research ID with every archived path, without live inputs."""
from . import z8_mta_proof as p, z8_mta_neighbor as n
from .z8_jlr96_official import REG, write_frozen
from concurrent.futures import ProcessPoolExecutor
ID='Z8.MS109b@0.1.0'
KEY='109b'
BUNDLE=REG/'ms109b-v0.1.0'
def verify_cost(c):
    assert p.allnames()[KEY]==ID and p.variants()[KEY]==p.RuleA(**p.read_json(p.T/'protocol.json')['parameters']['config'][KEY])
    full,late=p.entry(p.settings())
    combo,normal,log=full(c,KEY)
    p.same(combo,p.eng.load(p.T/f'{c}-{KEY}.npz'),'full window')
    proof=[]
    for s in p.scenes:
        x,t=(normal,log)if s=='normal'else late(c,KEY,s)
        path=n.W1/f'{s}-{c}.npz'
        archive=p.eng.load(path)
        check={**x,**{k:v for k,v in t.items()if k!='early'}}
        p.same(check,archive,s)
        count=94 if s=='native'else 1300
        assert len(x['nav'])==count+1
        proof.append(dict(cost=c,case=s,sha=p.digest(path),n=count))
        print(c,s,'ok',flush=True)
    return dict(cost=c,full=p.digest(p.T/f'{c}-{KEY}.npz'),n=len(combo['nav'])-1,paths=proof)
def replay():
    assert __debug__
    p.valid(p.T);p.valid(n.W1)
    assert p.read_json(n.W1/'protocol.json')['parameters']['version']==ID
    with ProcessPoolExecutor(2)as pool:cases=list(pool.map(verify_cost,p.COST))
    BUNDLE.mkdir(exist_ok=True,parents=True)
    write_frozen(BUNDLE/'parity.json',dict(id=ID,history_only=True,parity=cases,through=p.dates[-1]))
if __name__=='__main__':replay()
