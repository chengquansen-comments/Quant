"""Freeze the independent replay and cumulative-family audit."""
from room import *
import seal_sv
import robust
def finalize():
    freeze(single,protocol())
    table,data,ds=mm.single(single)
    _,history,ds0=mm.single(base.single)
    assert ds==ds0
    data.update({q:x for q,x in history.items()if q[2]=='normal' and q not in data})
    table.update(robust.analyze(ds,data,family,near,events))
    table['rank']=table.pop('rb_folds')
    for n,items in table.items():save(single,n,items)
    seal_sv.finish(single,dict(paths=len(load(single/'index.json')),primary=K,orders=False,promotion=False,forward=0,
       scripts={p.name:digest(p)for p in [Path(__file__),Path(mm.__file__),Path(robust.__file__),Path(seal_sv.__file__)]}))
if __name__=='__main__':finalize()
