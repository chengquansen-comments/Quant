"""Freeze the independent replay and cumulative-family audit."""
from alt29 import *
import seal_sv
import robust
def finalize():
    freeze(single,protocol())
    table,data,ds=mm.single(single)
    hashes(core.single)
    _,old0,ds0=mm.single(core.single)
    assert ds0==ds
    data.update({key:v for key,v in old0.items() if key not in data and key[2]=='normal'})
    hashes(firstpass.single)
    _,more,ds2=mm.single(firstpass.single)
    assert ds==ds2
    data.update({q:v for q,v in more.items() if q not in data and q[2]=='normal'})
    audit_family=[anchor,K]+[k for k in family if k not in (anchor,K)]
    table.update(robust.analyze(ds,data,audit_family,near,events))
    table['rank']=table.pop('rb_folds')
    for n,items in table.items():save(single,n,items)
    seal_sv.finish(single,dict(paths=len(load(single/'index.json')),primary=K,orders=False,promotion=False,forward=0,
       scripts={p.name:digest(p)for p in [Path(__file__),Path(mm.__file__),Path(robust.__file__),Path(seal_sv.__file__)]}))
if __name__=='__main__':finalize()
