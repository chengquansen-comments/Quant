from inner import *
from measure_sv import single
sys.path.insert(0,str(H.with_name('z8-sw02-20261226')))
import robust
if __name__=='__main__':
    freeze(run5,protocol())
    table,paths,days=single(run5)
    table.update(robust.analyze(days,paths,keys,neighbors,events))
    for name,rr in table.items():save(run5,name,rr)
    finish(run5,dict(primary=K,paths=len(load(run5/'index.json')),orders_enabled=False,forward=0,promote=False,
        scripts={p.name:digest(p)for p in [H/'seal5.py',H/'measure_sv.py',Path(robust.__file__)]}))
