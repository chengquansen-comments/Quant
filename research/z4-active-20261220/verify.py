"""Python 3.10+ standard-library evidence check. No market access."""
from pathlib import Path
from math import log,isclose
from hashlib import sha256
import json,gzip,itertools,sys
root=Path(__file__).resolve().parent
db=root/'data/local/soxs_template/research/z4-active_20261220'
def read(path):
    return json.loads(gzip.decompress(path.read_bytes()) if path.suffix=='.gz' else path.read_bytes())
def raw(tag):return read(db/(tag+'.json.gz'))
def sha(path):return sha256(path.read_bytes()).hexdigest()
def close(x,y):return isclose(x,y,abs_tol=1e-9,rel_tol=1e-9)
def check_cost(c):
    p=read(db/'protocol.json')['parameters'];a=raw(c+'-state')
    dates=a['dates'];ix=dates.index('2025-09-05')
    assert len(dates)==1301 and len(a['reviews'])==31
    for k in p['ids']:
        tag=c+'-'+k
        q=raw(tag);b=raw(tag+'-plan');nav=q['path']['nav'];curve=q['path']['calendar']
        assert len(curve)==1892 and nav[0]==100000 and len(nav)==1301
        h=dd=0
        for val in curve:
            assert val>0
            h=max(h,val);dd=max(dd,1-val/h)
        assert close(dd,q['metrics']['calendar_dd'])
        assert close((nav[-1]/nav[0])**(365.25/(len(curve)-1))-1,q['metrics']['cagr'])
        active=set()
        for i,(cap,flow,u,cf) in enumerate(zip(b['cap'],b['flow'],b['units'],b['coef'])):
            assert min(cap)>-1e-10 and close(sum(cap),1)
            if i<ix:assert cap[3]==0
            now=set()
            for j in range(8):
                take=sum(flow[j]);extra=sum(t[j] for t in flow)
                assert take<=cap[j]+1e-11 and extra<=.30*cap[j]+1e-11
                assert close((cap[j]-take+extra)*u[j],cf[j])
                if take>1e-12:
                    assert a['idle'][i][j]
                    if j<4:assert i>0 and abs(q['actual'][i-1][j])<1e-12
                for t,v in enumerate(flow[j]):
                    if not v:continue
                    assert v>0 and a['signal'][i][t] and j!=t
                    if k[:2] in ['N3','N5']:assert j//4==t//4
                    if (j,t) not in active:
                        assert i-1 in a['reviews']
                        assert all(a['idle'][d][j] for d in range(i-3,i))
                        assert all(a['live'][d][t] for d in range(i-2,i))
                    now.add((j,t))
            active=now
            if i<1300:
                assert close(sum(q['log_parts'][i]),log(nav[i+1]/nav[i]))
    print(c,'25 paths verified')
def score(series):
    h=x=1;dd=0
    for v in series:x*=1+v;h=max(h,x);dd=max(dd,1-x/h)
    return (x**(252/len(series))-1)/dd
def verify_pbo():
    for scope,r in read(db/'family.json').items():
        m=raw('matrix-'+scope)
        w=8;n=len(m['main']);k,z=divmod(n,w)
        groups=[range(i*k+min(i,z),(i+1)*k+min(i+1,z)) for i in range(w)]
        def values(ids):
            subset=[i for j in ids for i in groups[j]]
            return [min(score([t[i][j] for i in subset]) for t in m.values()) for j in range(len(r['keys']))]
        fails=[]
        for s in itertools.combinations(range(w),w//2):
            x=values(s);y=values([i for i in range(w) if i not in s]);hit=y[x.index(max(x))]
            fails.append((sum(t<hit for t in y)+(y.count(hit)+1)/2)/(len(y)+1)<.5)
        p=sum(fails)/len(fails)
        assert close(p,r['pbo']['8']['pbo'])
        print(scope,len(r['keys']),p)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    for n,v in read(root/'manifest.json').items():assert sha(root/n)==v
    result=read(db/'results.json')
    for fn,v in (result['artifacts_sha256']|{'protocol.json':result['protocol_sha256']}).items():assert sha(db/fn)==v
    for fn,v in read(db.parent.parent/'backtest_catalog'/db.name/'backtest_record.json')['artifacts_sha256'].items():assert sha(db/fn)==v
    for c in ['main','stress']:check_cost(c)
    if '--quick' not in sys.argv:verify_pbo()
