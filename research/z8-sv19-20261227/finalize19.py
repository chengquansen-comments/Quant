"""Finalize portfolio metrics against both J01 and SV12."""
import sys
if sys.argv[1]=='main':
    from carry19 import *
else:
    from carry22 import *
import portfolio as pf,seal_sv,lens
def close():
    freeze(targetdir,protocol())
    aux,raw=meas.reader(targetdir)
    with np.load(ref1/'paths.npz')as x,np.load(sv.clock/'clock.npz')as b:
        assert x['dates'].tolist()==aux['dates'].tolist()==b['dates'].tolist()
        npstore(targetdir,'events',repairs=x['repairs'],sector=x['prices'].mean(1),phase=b['semi21'][:-1])
    def pressure(held,capital):return tier.g.stress(held,tier.g.SEVERE,capital,tier.TABLE)
    tables,data,ds=pf.full(targetdir,pressure)
    cfg=load(targetdir/'protocol.json')
    for fn in (lens.assess,lens.extra):
        tables.update(fn(aux,raw,cfg,targetdir))
    parent={}
    if targetdir==lens.linked:
        parent['main']=hashes(lens.combo)
        _,d=meas.reader(lens.combo)
        data.update({i:t for i,t in d.items() if i[2]=='normal' and i not in data})
    for c in costs:
        for case,alias in [('walk0','walk'),('walk504','roll')]:data[c,K,alias]=data[c,K,case]
    audit=sv.robust.analyze(ds,data,keys,list(map(version,a.near)),a.events)
    audit['portfolio_rank']=audit.pop('rb_folds')
    audit['schedule']=meas.rows(a.single/'folds.csv')
    tables.update(audit)
    for n,rr in tables.items():save(targetdir,n,rr)
    seal_sv.finish(targetdir,dict(primary=K,secondary=A,paths=len(raw),promotion=False,orders=False,independent_forward=0,
        archive=parent,audit={p.name:digest(p)for p in (Path(__file__),Path(pf.__file__),Path(lens.__file__),Path(seal_sv.__file__))}))
if __name__=='__main__':close()
