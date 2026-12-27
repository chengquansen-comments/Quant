"""Assemble the J01 conditional three-sleeve audit. No rendering or live operations."""
from joint import *
import portfolio as pf,analysis5
sys.path.insert(0,str(Path(__file__).resolve().parent))
import seal
from pathlib import Path
def finalize():
    freeze(targetdir,protocol())
    aux,raw=meas.reader(targetdir)
    with np.load(ref1/'paths.npz')as x,np.load(sv.clock/'clock.npz')as b:
        assert x['dates'].tolist()==aux['dates'].tolist()==b['dates'].tolist()
        npstore(targetdir,'events',repairs=x['repairs'],sector=x['prices'].mean(1),phase=b['semi21'][:-1])
    def pressure(held,capital):return tier.g.stress(held,tier.g.SEVERE,capital,tier.TABLE)
    tables,data,ds=pf.full(targetdir,pressure)
    tables.update(analysis5.assess(aux,raw,load(targetdir/'protocol.json')))
    for prefix,lib in [('all',firstpass),('em',a)]:
        for c in costs:
            for case,alias in [('walk0','walk'),('walk504','roll')]:
                data[c,version(lib.K),alias]=data[c,version(lib.K),case]
        family=list(map(version,lib.keys))
        audit=sv.robust.analyze(ds,data,family,list(map(version,lib.near)),a.events)
        audit['portfolio_rank']=audit.pop('rb_folds')
        audit['schedule']=meas.rows(lib.single/'folds.csv')
        tables.update({prefix+'_'+name:items for name,items in audit.items()})
    for n,rr in tables.items():save(targetdir,n,rr)
    seal.finish(targetdir,dict(primary=K,secondary=A,paths=len(raw),promotion=False,orders=False,independent_forward=0,
        audit={p.name:digest(p)for p in (Path(__file__),Path(pf.__file__),Path(analysis5.__file__),Path(seal.__file__))}))
if __name__=='__main__':finalize()
