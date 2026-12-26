"""Post hoc falsification. Under identical live inventory, a smaller buy goal cannot unlock a larger tranche."""
from .z8_wx07_risk_r2 import *
from . import z8_wx07_risk_r2 as prior
out=R/'z8-wx07-monotone_20261226'
test=R/'z8-wx08-monotone-check_20261226'
native=R/'z8-wx08-monotone-baskets_20261226'
final=R/'z8-wx08-monotone-eval_20261226'
rename=lambda k:'M'+k[1:] if k.startswith('L') else 'K'+k[1:]
variants={rename(k):v for k,v in prior.variants.items()if k[0]in 'LJ' and k!='J01'}
center=['M20','K20-50'];main=['J01',*center];names=['J01',*variants]
neighbors={rename(k):[rename(n)for n in ns]for k,ns in prior.neighbors.items()if k[0]in 'LJ'}
ids={k:j1 if k=='J01' else ('Z8.WX07-' if k[0]=='M'else 'Z8.WX08-')+k+'@0.1.0'for k in names}
def patch(src):
    src=prior.edit(src)
    def change(a,b):
        nonlocal src
        assert src.count(a)==1
        src=src.replace(a,b)
    change('        wxcap(i,carry,common,initial)','''        uncut=common.copy()
        wxcap(i,carry,common,initial)''')
    change('            unconstrained=(planned-held)*eq/px','''            candidate=f
            original=planned.copy()
            original[:4]=uncut[:4]*initial/anchor[:4]*px[:4]/eq
            outer=p.overlap(held,original)
            keep_len=len(capacity)
            base_fraction=fraction(held,original-outer,eq,day)
            del capacity[keep_len:]
            if wxprobe(i,candidate,base_fraction,held,original,planned,eq):
                f=min(f,base_fraction)
                assert np.all((f*(planned-keep))[:4]<=((original-outer)*base_fraction)[:4]+1.e-8)
            unconstrained=(planned-held)*eq/px''')
    return src
compile_variant=fixed.locally(prior.instrument.__wrapped__,edit=patch)
compile_variant=lru_cache(None)(compile_variant)
def execute(c,k,case='normal',sch=None,native=None,continuous=False,alt=None):
    record=[];key=k
    def probe(i,f,g,held,original,planned,eq):
        nonlocal key
        key=(sch or {}).get(i,key)
        raw=((original-held)[:4].clip(min=0)*eq).sum()
        adjusted=((planned-held)[:4].clip(min=0)*eq).sum()
        record.append((i,f,g,raw,adjusted,eq))
        return key!='J01'
    def instrument(amt,fix):return fixed.locally(compile_variant(amt,fix),wxprobe=probe)
    fn=fixed.locally(prior.execute,instrument=instrument,variants=variants)
    y=fn(c,k,case,sch,native,continuous,alt)
    if native is None:y.probe=np.array(record)
    return y
def trial(task):
    c,k,s=task
    y=execute(c,k,s);d=observe(y,c)
    orders,p,b=flowdetail(y)
    d.update(sales=orders,peaks=p,bought=b,stage=y.stage,chosen=y.source['chosen'],first=peaks(y),severe=heavy(y)[1][:,:2],probe=y.probe)
    if k=='J01':
        with np.load(prior.out/'parts'/f'{c}-{k}-{s}.npz')as ref:np.testing.assert_array_equal(ref['nav'],d['nav'])
    dest=out/'parts'/f'{c}-{k}-{s}.npz';store(dest,**d)
    return dict(cost=c,key=k,scenario=s,file=dest.name,sha256=digest(dest),error=y.source['error'])
def run():
    (out/'parts').mkdir(parents=True,exist_ok=True)
    p=read_json(prior.out/'protocol.json')
    p.update(strategy_id='Z8.WX07-monotone',variants=ids,controls=[j1],data_visibility=dict(parent=verified(prior.out),code=digest(Path(__file__)),input=digest(prior.out/'features.npz')))
    p['parameters'].update(primary=center,neighbors=neighbors,settings=variants,labels=dict(M='L加同库存新增上限',K='J加同库存新增上限'),posthoc='首轮观察2025年5月风险逆转后反证。J01主/压风险分档介入11/10日，均在前段；L20为9/9日。用相同库存与权益重算未折减时能放行的新增比例，取原、新比例更小者。M为L20加约束，K为J20-50加约束，相邻档沿用原配置。不追认前瞻，不代表与另一独立路径库存相同。')
    freeze(out,p)
    print('frozen',flush=True)
    tasks=[(c,k,s)for k in names for c in cost for s in (cases if k in main else ['normal'])]
    with ProcessPoolExecutor(3,initializer=base.boot,initargs=(base.prepare(),))as pool:
        rr=list(pool.map(trial,tasks))
    rowsave(out,'index.csv',rr);finish(out,dict(paths=len(rr),forward=0));print(verified(out))
if __name__=='__main__':run()
