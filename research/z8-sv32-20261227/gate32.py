"""Retain both the frozen SV32 family and the deduplicated historical sensitivity analysis."""
from pathlib import Path
import sys,hashlib,json
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(Path.cwd()),str(D.with_name('z8-sw02-20261226'))]
import robust
import verify32 as rpt
def oldnav(d,account,keep,seen,receipts):
    o=rpt.load(d/'results.json')
    for f,h in [('protocol.json',o['protocol_sha256']),*o['artifacts_sha256'].items()]:
        assert rpt.sha(d/f)==h
    receipts[d.parent.name+'/'+d.name]=rpt.sha(d/'results.json')
    with np.load(d/'paths.npz')as z:
        items=rpt.load(d/'index.json')
        for entry in items:
            c,k,t=(entry[q]for q in ('cost','key','case'))
            if t!='normal' or k.startswith('Z8.SV25-') or (c,k,t) in keep:continue
            p=str(entry['i'])+'_'
            if account:
                subset={f:z[p+f]for f in ('nav','cal','legs','gross')}
            else:
                x=z[p+'x'][-1301:];v=x[:,0]
                empty=np.zeros(len(v)-1)
                subset=dict(nav=v,cal=v,gross=np.c_[empty,x[:-1,2],empty],legs=np.c_[empty,np.diff(v)/v[:-1],empty])
            assert len(subset['nav'])==1301
            # A pure relabel or an exactly identical daily return series adds no new economic evidence.
            keep[c,k,t]=subset
            if k not in seen:seen.append(k)
def run(d):
    cfg,ds,paths=rpt.read_paths(d)
    p=cfg['parameters'];family=p['family']
    short='account' if d==rpt.portfolio else 'semi'
    receipts={}
    for large in (False,True):
        use=list(family)
        if large:
            source=rpt.R.parent
            for n in (['z8-sv24_20261227/portfolio','z8-sv25_20261227/portfolio','z8-sv25_20261227/linked','z8-sv25_20261227/last-linked','z8-sv25_20261227/check-linked']if short=='account'else
                      ['z8-sv25_20261227/inside-r2','z8-sv25_20261227/follow','z8-sv25_20261227/last','z8-sv25_20261227/check']):
                oldnav(source/n,short=='account',paths,use,receipts)
            dup=set();unique=[]
            for k in use:
                series=[paths[c,k,'normal']['nav'] for c in ('main','stress')]
                sig=tuple(hashlib.sha256(np.diff(np.log(v)).round(10).tobytes()).hexdigest()for v in series)
                if k in family or sig not in dup:
                    unique.append(k)
                    dup.add(sig)
            use=unique
        tables=robust.analyze(ds,paths,use,p['neighbors'],p['events'])
        prefix=short+('_archive_' if large else '_')
        selected=['rb_pbo','rb_gates','rb_windows','rb_concentration','rb_compare','rb_events','rb_neighbors','rb_matched','rb_dsr','rb_family']
        rpt.save({prefix+k:tables[k]for k in selected},True)
        print(short,'archive'if large else 'local',len(use))
    f=D/(short+'_sources.json')
    if not f.exists():
        with f.open('xb')as w:w.write((json.dumps(receipts,indent=2,sort_keys=True)+'\n').encode())
    assert rpt.load(f)==receipts
if __name__=='__main__':run(rpt.inside if sys.argv[1]=='inside'else rpt.portfolio)
