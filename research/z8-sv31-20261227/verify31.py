"""Portable SV31 equivalence checks. Requires only Python and NumPy."""
from pathlib import Path
from itertools import product
from math import isclose
import csv,io,json,hashlib,sys
import numpy as np
from core31 import gear
H=Path(__file__).resolve().parent
R=H if (H/'exact').exists()else H.parents[1]/'data/local/soxs_template/research/z8-sv31_20261227'
def read(f):return json.loads(f.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def proof():
    # Logical exhaustive check of the previous three-layer combination against the single selector.
    result=[]
    for cut,low,bull,risk,long_ok,short_ok in product((False,True),repeat=6):
        for gross in [0.,.8,np.nextafter(.9,0.),.9,np.nextafter(.9,1.),1.7]:
            permission=bull and not risk and long_ok and short_ok and gross>=.90
            requested=1.25 if permission and gross*1.25>1 else 1.
            reduced=min(.75,requested)if cut else requested
            original=2. if low and bull and not risk and reduced>=requested and 2.>requested else reduced
            new=gear(cut,low,bull,risk,long_ok,short_ok,gross)
            assert new==original
            result.append(dict(cut=int(cut),reversal=int(low),bull=int(bull),risk=int(risk),long_ok=int(long_ok),
                   short_ok=int(short_ok),gross=format(gross,'.17g'),prior=original,single=new))
    assert len(result)==384
    return result
def summary():
    table=[]
    for sub in ['exact','combined']:
        d=R/sub
        meta=read(d/'results.json')
        assert sha(d/'protocol.json')==meta['protocol_sha256']
        for key,h in meta['artifacts_sha256'].items():assert sha(d/key)==h,key
        idx=read(d/'index.json')
        assert len(idx)==len({(v['case'],v['cost'],v['key'])for v in idx})==(40 if sub=='exact'else 88)
        with np.load(d/'paths.npz',allow_pickle=False)as z:
            for row in idx:
                fields=[name[4:]for name in row if name.startswith('max_')]
                k=str(row['i'])+'_'
                if sub=='exact':
                    assert row['old_order_hash']==row['new_order_hash']
                    assert row['old_transfer_hash']==row['new_transfer_hash']
                    assert row['old_transfers']==row['new_transfers']
                    assert z[k+'balances'].shape==(2499,2*row['new_slots'])
                    np.testing.assert_allclose(abs(z[k+'exp']).sum(1),z[k+'x'][:,2],rtol=1.e-10,atol=1.e-11)
                    assert z[k+'x'][:,3:5].max()<=1.7+1.e-10
                checks=[]
                for field in fields:
                    value=z[k+field];ref=z[k+'ref_'+field]
                    assert np.isfinite(value).all()and np.isfinite(ref).all()
                    error=abs(value-ref)
                    assert abs(float(error.max())-row['max_'+field])<1.e-15
                    checks.append(np.allclose(value,ref,rtol=1.e-10,atol=1.e-11 if sub=='exact'else 1.e-10))
                if sub=='exact':
                    v=z[k+'x'][-1301:,0];r=z[k+'ref_x'][-1301:,0];y=v;x=r
                    hist=z[k+'levels'][-1300:,0]
                    assert set(np.unique(hist))<=set([.75,1.,1.25,2.])
                else:
                    v=z[k+'nav'];r=z[k+'ref_nav'];x=z[k+'ref_cal'];y=z[k+'cal']
                    np.testing.assert_allclose(np.diff(v)/v[:-1],z[k+'legs'].sum(1),atol=1e-9,rtol=1.e-9)
                    hist=[]
                assert min(v)>0 and min(y)>0
                t=1-y/np.maximum.accumulate(y);t0=1-x/np.maximum.accumulate(x)
                total=v[-1]/v[0];b=r[-1]/r[0]
                n=len(v)-1
                days=z['dates'][-n-1:].tolist()
                years=float((np.datetime64(days[-1])-np.datetime64(days[0]))/np.timedelta64(1,'D'))/365.25
                nav_return=np.diff(v)/v[:-1]
                table.append(dict(layer=sub,cost=row['cost'],key=row['key'],baseline=row['baseline'],case=row['case'],
                   start=days[0],end=days[-1],n=n,within_bounds=int(all(checks)),multiple=total,cagr=total**(1/years)-1,dd=t.max(),
                   old_multiple=b,old_dd=t0.max(),relative=total/b-1,dd_change=t.max()-t0.max(),
                   tail=-np.mean(np.sort(nav_return)[:int(np.ceil(n*.05))]),
                   days15=sum(t>=.15),days20=sum(t>=.2),max_nav_diff=float(abs(v-r).max())))
    return table
def encode(rows):
    buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader()
    for row in rows:w.writerow({n:format(v,'.12g') if isinstance(v,(float,np.floating))else v for n,v in row.items()})
    return buf.getvalue().encode('utf8')
def run(write=False):
    if (H/'manifest.json').exists():
        for key,h in read(H/'manifest.json').items():assert sha(H/key)==h,key
    for title,values in [('truth_table',proof()),('summary',summary())]:
        f=H/(title+'.csv')
        if write and not f.exists():
            with f.open('xb')as w:w.write(encode(values))
        assert f.read_bytes()==encode(values)
        print(title,len(values),sum(v.get('within_bounds',1) for v in values))
if __name__=='__main__':run('--record'in sys.argv)
