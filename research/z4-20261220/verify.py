"""Run with Python 3.10+ from any directory, standard library only."""
import hashlib,json,gzip,math,itertools
from pathlib import Path
root=Path(__file__).resolve().parent
def read(p):return json.loads(gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(x):
    if not x:raise ValueError('Z4 verification failed')
for name,sha in read(root/'manifest.json').items():check(digest(root/name)==sha)
parent=root/'data/local/soxs_template'
for folder in (parent/'research').iterdir():
    if not folder.is_dir():continue
    r=read(folder/'results.json')
    check(digest(folder/'protocol.json')==r['protocol_sha256'])
    for n,sha in r['artifacts_sha256'].items():check(digest(folder/n)==sha)
    for n,sha in read(parent/'backtest_catalog'/folder.name/'backtest_record.json')['artifacts_sha256'].items():check(digest(folder/n)==sha)
p=parent/'research/z4-pool_20261220'
keys=read(p/'protocol.json')['parameters']['variants']
check(len(keys)==91)
def same(a,b):return math.isclose(a,b,abs_tol=1e-9,rel_tol=1e-9)
def dd(x):
    top=x[0];worst=0
    for v in x:
        top=max(v,top);worst=max(worst,1-v/top)
    return worst
for c in ['main','stress']:
    for k in keys:
        item=read(p/f'{c}-{k}.json.gz')
        for q in [item]+[item[j] for j in ('native','half','delay') if j in item]:
            a=q['path']['nav'];b=q['path']['calendar'];v=q['metrics']
            check(a[0]==100000 and same(a[-1],b[-1]) and min(b)>0)
            ann=(a[-1]/a[0])**(365.25/(len(b)-1))-1
            check(same(ann,v['cagr']) and same(ann/dd(a),v['calmar']) and same(dd(b),v['calendar_dd']))
    panel=read(parent/f'research/z4-panel_20261220/{c}.json.gz')
    y=read(p/f'{c}-A0.json.gz')['path']['nav']
    check(len(y)==1301 and len(panel['contributions'])==1300)
    check(max(abs(u*(1+sum(row))-v) for u,v,row in zip(y,y[1:],panel['contributions']))<1e-6)
    for i in [5,6,7]:
        for n in [2,5,10]:
            check(read(p/f'{c}-A{i}.json.gz')['path']==read(p/f'{c}-A{i}-copy{n}.json.gz')['path'])
    print(c,'91 paths + 8-leg reconciliation OK')
def score(v):
    x=peak=1.;worst=0.
    for a in v:
        x*=1+a;peak=max(x,peak);worst=max(worst,1-x/peak)
    return (x**(252/len(v))-1)/worst
for scope,r in read(p/'family.json').items():
    M=read(p/f'returns-{scope}.json.gz')
    for w in (6,8):
        groups=[];n=len(M['main']);h,b=divmod(n,w)
        for j in range(w):
            l=j*h+min(j,b);groups.append(range(l,l+h+(j<b)))
        def evaluate(selection):
            ids=[x for j in selection for x in groups[j]]
            return [min(score([m[i][k] for i in ids]) for m in M.values()) for k in range(len(r['keys']))]
        trials=[]
        for sel in itertools.combinations(range(w),w//2):
            train=evaluate(sel);test=evaluate([i for i in range(w) if i not in sel])
            best=test[train.index(max(train))]
            trials.append((sum(z<best for z in test)+(test.count(best)+1)/2)/(len(test)+1)<.5)
        result=sum(trials)/len(trials)
        check(same(result,r['pbo'][str(w)]['pbo']))
        print(scope,w,'PBO',round(result,6))
print('Z4 verified')
