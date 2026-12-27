"""Finalize portfolio metrics against both J01 and SV12."""
from carry29 import *
import portfolio as pf,seal_sv,lens25 as lens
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
    parent={'archive':hashes(a.prior)}
    parent['main']=hashes(a.core.combo)
    _,prev=meas.reader(a.core.combo)
    data.update({key:v for key,v in prev.items() if key not in data and key[2]=='normal'})
    parent['followup']=hashes(a.firstpass.combo)
    _,follow=meas.reader(a.firstpass.combo)
    data.update({q:v for q,v in follow.items() if q not in data and q[2]=='normal'})
    old={(q['cost'],q['key']):q['i']for q in load(a.prior/'index.json')if q['case']=='normal'}
    with np.load(a.prior/'paths.npz')as ar:
        for c in costs:
            for k in keys:
                if (c,k,'normal')not in data:
                    data[c,k,'normal']={n:ar[str(old[c,k])+'_'+n]for n in ('nav','cal','legs','gross')}
    for c in costs:
        for case,alias in [('walk0','walk'),('walk504','roll')]:data[c,K,alias]=data[c,K,case]
    audit_family=[BASE,K]+[k for k in keys if k not in (BASE,K)]
    audit=sv.robust.analyze(ds,data,audit_family,list(map(version,a.near)),a.events)
    audit['portfolio_rank']=audit.pop('rb_folds')
    audit['schedule']=meas.rows(a.single/'folds.csv')
    tables.update(audit)
    for n,rr in tables.items():save(targetdir,n,rr)
    seal_sv.finish(targetdir,dict(primary=K,secondary=A,paths=len(raw),promotion=False,orders=False,independent_forward=0,
        archive=parent,audit={p.name:digest(p)for p in (Path(__file__),Path(pf.__file__),Path(lens.__file__),Path(seal_sv.__file__))}))
if __name__=='__main__':close()
