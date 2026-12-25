"""Historical search adjustment for J01. Exclude unrelated same-number signal from selection."""
from .z8_jmix_run import *
from . import z8_durable_audit as da
out=root.with_name('z8-jmix195-history_20261225')
def run():
    out.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J01-history',data_visibility=dict(source=verify(root),parent={q.name:verify(q)for q in [*da.extra_paths,du.audit,st.out,cyc.out,last.out]},script=digest(Path(__file__))))
    freeze(out,p)
    da.start()
    _,ids,h=locally(da.teststats,save=lambda *a:None,gate=SimpleNamespace(audit=SimpleNamespace(pbo=lambda *a:None)))()
    prior=ids['funded'];start=da.base56.start
    assert prior==[v['key']for v in data(du.audit,'history')]
    store0={c:[h['funded',c]]for c in cost}
    print('source',len(prior),start,flush=True)
    def get(folder,keys,c):
        rows=data(folder,'metrics')
        with np.load(folder/'paths.npz')as a:
            assert a['dates'].tolist()==du.dates
            idx={q['key']:j for j,q in enumerate(rows) if q['cost']==c and q['mode']=='funded' and q['scenario']=='normal'}
            y=a['nav'][[idx[k]for k in keys]].T
        return np.diff(y,axis=0)/y[:-1]
    for lib in (cyc,st,last):
        ks=[k for k in lib.family if k not in prior]
        for c in cost:store0[c].append(get(lib.out,ks,c)[start:])
        prior+=ks
    focus=[j1,*neighbors[j1]]
    allkeys=[*prior,*family]
    assert len(allkeys)==len(set(allkeys))
    mat={c:get(root,family,c) for c in cost}
    full={c:np.column_stack([*store0[c],mat[c][start:]]) for c in cost}
    report={}
    for tag,keys,arr in [('focus',focus,{c:get(root,focus,c) for c in cost}),('searched',family,mat),('prior',allkeys,full)]:
        for n in [6,8]:
            a=gate.audit.pbo(arr,n,keys)
            report[tag+str(n)]=a;print(tag,n,a['pbo'],flush=True)
    dsr={c:gate.dsr(full[c],allkeys.index(j1),len(allkeys)) for c in cost}
    rowsave(out,'history.csv',[dict(index=i,key=k) for i,k in enumerate(allkeys)])
    finish(out,du.u.r.clean(dict(pbo=report,dsr=dsr,count=len(allkeys),start=du.dates[start],forward=0)))
    print(verify(out))
if __name__=='__main__':run()
