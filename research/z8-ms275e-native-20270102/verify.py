"""Read-only verification of the published native replay. Python + NumPy only."""
from pathlib import Path
import sys,os,hashlib,json,csv,importlib.util
import numpy as np
assert __debug__
here=Path(__file__).resolve().parent
base=Path.cwd() if '--workspace' in sys.argv else here
os.chdir(base)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
manifest=json.loads((here/'manifest.json').read_bytes())
for f,v in manifest.items():
 p=(here if '/'not in f else base)/f
 assert sha(p)==v,f
spec=importlib.util.spec_from_file_location('audit',base/'tools/soxs_template/z8_ms275e_native_diff.py')
a=importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
binding=a.read(a.CAT/'native.binding.json')
for f,v in binding['seals'].items():
 assert a.check(a.H/f)==v
for label,path in [('html',a.CAT/'native.html'),('report',a.H/'report.md'),('state',a.H/'state.json'),('code',base/'tools/soxs_template/z8_ms275e_native_report.py')]:
 assert sha(path)==binding[label]
for cost in ('main','stress'):
 ref=a.compare(cost)
 assert all(not r['failed'] for r in ref['checks'])
 for name,rows in ref.items():
    old=[r for r in a.loadcsv(a.D/(name+'.csv')) if r['cost']==cost]
    assert len(old)==len(rows),(name,len(rows),len(old))
    for i,(x,y) in enumerate(zip(rows,old)):
        for k,v in x.items():
            if str(v)==y[k]:continue
            assert np.isclose(float(y[k]),float(v),atol=1e-12,rtol=1e-11),(name,i,k)
 p=a.H/('04-native-'+cost)
 meta=a.read(p/'metrics.json')
 assert meta['Days']==2048 and meta['Common']==1410 and meta['Decisions']==1300
 assert meta['Fills']==len(ref['crypto_fills'])
 print(cost,meta['Fills'],meta['CAGR'],meta['MaxDrawdown'],ref['overview'][0]['failed'])
print('verified',len(manifest),'files')
