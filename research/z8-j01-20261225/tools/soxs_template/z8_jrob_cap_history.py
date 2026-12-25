"""Historical search adjustment for J01. Exclude unrelated same-number signal from selection."""
from .z8_jrob_cap_run import *
from . import z8_durable_audit as da
out=root.with_name('z8-jrob12-14-history_20261225')
def run():
    out.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J12-14-history',data_visibility=dict(source=verified(root),prior=verified(original_audit.history.out),parent={q.name:verify(q)for q in [*da.extra_paths,du.audit,st.out,cyc.out,last.out]},script=digest(Path(__file__))))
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
    for c in cost:store0[c].append(get(home,parent.family,c)[start:])
    prior+=parent.family
    assert prior==[v['key']for v in data(original_audit.history.out,'history')]
    first=root.with_name('z8-jrob07-11_20261225')
    previous=list(read_json(first/'protocol.json')['variants'])
    assert verified(first)
    for c in cost:store0[c].append(get(first,previous,c)[start:])
    prior+=previous
    focus=primary
    allkeys=[*prior,*family]
    assert len(allkeys)==len(set(allkeys))
    mat={c:get(root,family,c) for c in cost}
    full={c:np.column_stack([*store0[c],mat[c][start:]]) for c in cost}
    report={}
    for n in (6,8):
        report['warm'+str(n)]=gate.audit.pbo({c:m[126:] for c,m in mat.items()},n,family)
    for tag,keys,arr in [('focus',focus,{c:get(root,focus,c) for c in cost}),('searched',family,mat),('prior',allkeys,full)]:
        for n in [6,8]:
            a=gate.audit.pbo(arr,n,keys)
            report[tag+str(n)]=a;print(tag,n,a['pbo'],flush=True)
    dsr={k:{c:gate.dsr(full[c],allkeys.index(k),len(allkeys)) for c in cost} for k in primary}
    rowsave(out,'history.csv',[dict(index=i,key=k) for i,k in enumerate(allkeys)])
    finish(out,du.u.r.clean(dict(pbo=report,dsr=dsr,count=len(allkeys),start=du.dates[start],forward=0)))
    print(verify(out))
if __name__=='__main__':run()
