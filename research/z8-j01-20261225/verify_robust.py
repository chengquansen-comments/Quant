"""Offline cash, equity, windows, fee and evidence consistency checks."""
from pathlib import Path
import numpy as np,hashlib,json,csv
def verify(path):
    read=lambda name:json.loads(path(name).read_bytes())
    rows=lambda name:list(csv.DictReader(path(name).open(encoding='utf-8-sig')))
    sha=lambda name:hashlib.sha256(path(name).read_bytes()).hexdigest()
    for n,h in read('manifest.json').items():
        if 'jrob' in n.lower() or n in ('Z8-robust.md','verify_robust.py'):assert sha(n)==h,n
    b='data/local/soxs_template/'
    cat=b+'backtest_catalog/z8-jrob07-14-offsets_20261225/J01-robustness'
    ref=read(cat+'.binding.json');assert sha(cat+'.html')==ref['html']
    for folder,h in ref['sources'].items():
        if 'jrob' not in folder:continue
        prefix=b+'research/'+folder+'/'
        assert h==sha(prefix+'results.json')
        obj=read(prefix+'results.json')
        assert sha(prefix+'protocol.json')==obj['protocol_sha256']
        for file,x in obj['artifacts_sha256'].items():assert sha(prefix+file)==x,file
    checks=0;native=0;challenged=0
    for g in ('07-11','12-14'):
        p=b+'research/z8-jrob'+g
        root=p+'_20261225/';z=np.load(path(root+'paths.npz'))
        assert len(z['dates'])==1301
        for i,r in enumerate(rows(root+'metrics.csv')):
            y=z['nav'][i];daily=z['cal'][i]
            assert y[0]==100000 and abs(y[-1]-float(r['ending']))<1.e-5
            assert abs(max(1-daily/np.maximum.accumulate(daily))-float(r['calendar_dd']))<1.e-10
            np.testing.assert_allclose(z['legs'][i].sum(1),np.diff(y),rtol=0,atol=1e-5)
            checks+=1
        for r in rows(root+'ledger.csv'):
            assert abs(float(r['equity'])-float(r['principal'])-float(r['locked']))<1e-5
            if float(r['reserve'])>1.e-10:assert float(r['requestC'])+float(r['requestV'])<1e-10
        x=p+'-native_20261225/';ny=np.load(path(x+'native.npz'))['nav']
        for i,r in enumerate(rows(x+'native.csv')):
            assert len(ny[i])==95 and abs(ny[i][-1]/float(r['seed'])-1-float(r['total']))<1.e-9
            native+=1
        x=p+'-check_20261225/';q=np.load(path(x+'contrast.npz'))['nav']
        for i,r in enumerate(rows(x+'contrast.csv')):
            assert abs(q[i,-1]-float(r['ending']))<1.e-5
            challenged+=1
    print('Verified',checks,'full paths',native,'native paths',challenged,'cross checks')
if __name__=='__main__':verify(lambda n:Path(__file__).resolve().parent/n)
