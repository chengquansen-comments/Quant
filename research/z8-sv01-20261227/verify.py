"""Portable independent recomputation and integrity checks. Python + NumPy only."""
import math,json,hashlib,csv,tempfile
from pathlib import Path
import numpy as np
import calculate as calc
import board
H=Path(__file__).resolve().parent
if (H/'run').is_dir():
    one,two,three=H/'run',H/'open',H/'drift'
else:
    r=H.parents[1]/'data/local/soxs_template/research'
    one,two,three=[r/('z8-'+n+'_20261227')for n in ('sv01-r2','sv02','sv03')]
def rows(f):return list(csv.DictReader(f.open(encoding='utf-8-sig')))
def close(a,b):return math.isclose(float(a),float(b),rel_tol=2.e-9,abs_tol=1.e-9)
def verify_common(folder):
    r=calc.load(folder/'results.json')
    assert calc.digest(folder/'protocol.json')==r['protocol_sha256']
    for n,h in r['artifacts_sha256'].items():assert calc.digest(folder/n)==h,n
def check_outer(root,kind):
    a=kind==2
    z=np.load(root/('exact.npz' if a else 'drift.npz'))
    days=z['ds'][-len(z['n0']):].tolist()
    cut=days.index('2021-10-06')
    m={};bb={}
    for t in rows(root/('index_open.csv' if a else 'drift_index.csv')):
        m[t['cost'],t['key'],t['case']]=t['i']
        if t['key'].startswith('soxs-') and t['case']=='normal':bb[t['cost']]=t['key']
    for t in rows(root/('outer.csv' if a else 'drift.csv')):
        c,k,case=t['cost'],t['key'],t['case']
        i=m[c,k,case]
        ref=m[c,bb[c],'extra' if case=='extra' else 'normal']
        b,e={'main':(cut,len(days)-1),'all':(0,len(days)-1),'early':(0,cut)}[t['period']]
        s=slice(b,e+1)
        x=z['n'+i][s];y=z['n'+ref][s]
        assert min(x)>0
        stats=calc.performance(days[s],x,x,y,[0])
        for field in ('multiple','cagr','dd','calmar','relative','d15','d20','underwater','es','capture'):
            assert close(t[field],stats[field]),(k,case,field)
        assert close(t['gross'],z['g'+i][b:e].mean())
    if a:
        for c in bb:
            input=z[c+'_share'][-len(days):]
            for j,(k,p) in enumerate(calc.load(root/'protocol.json')['variants'].items()):
                if k.startswith('soxs-'):continue
                scale=calc.sig.policy(z['prices'],z['spy'],input,p[1])['mult']
                keys=[q['key'] for q in rows(root/'index_open.csv')if q['case']=='normal' and q['cost']==c]
                np.testing.assert_allclose(scale,z[c+'_factors'][keys.index(k),-len(days):])
        for t in rows(root/'orders_open.csv'):
            if '-increment@'in t['key']:
                assert float(t['carried'])-1e-10<=float(t['adjusted'])<float(t['original'])
    else:
        for t in rows(root/'drift_actions.csv'):
            h,g,f=[float(t[k]) for k in ['carried','target','new']]
            assert min(h,g)-1e-9<=f<=max(h,g)+1e-9
    print('SV0'+str(kind),len(m),'opening paths checked')
def main():
    for folder in [one,two,three]:verify_common(folder)
    if (H/'run').is_dir():
        for f,digest in calc.load(H/'manifest.json').items():assert calc.digest(H/f)==digest,f
    aux,data,log=calc.read(one)
    tab=calc.compute(aux,data,log)
    for n,items in tab.items():
        recorded=rows(one/(n+'.csv'))
        assert len(items)==len(recorded)
        for row,ref in zip(items,recorded):
            for k,val in row.items():
                if val is None:assert ref[k]==''
                elif str(val)!=ref[k]:assert close(ref[k],val),(n,k,val,ref[k])
    for c in calc.COSTS:
        d=np.log(data[c,calc.K,'normal']['nav']/data[c,calc.BASE,'normal']['nav'])
        groups=calc.load(one/'protocol.json')['parameters']['events']
        vals=[float(t['log_effect'])for t in rows(one/'rb_events.csv') if t['cost']==c]
        np.testing.assert_allclose(vals,[d[h]-d[l]for l,h in groups],atol=1e-9)
        for rec in rows(one/'rb_windows.csv'):
            if rec['cost']!=c:continue
            w=int(rec['width']);start=(len(d)-1)%w if rec['side']=='tail' else 0
            wins=0
            for l in range(start,len(d)-w,w):
                s=slice(l,l+w+1)
                def score(k):
                    v=data[c,k,'normal']['nav'][s]
                    return calc.performance(aux['dates'][s],v,v,v,[0])['calmar']
                wins+=score(calc.K)>score(calc.BASE)+1e-10
            assert wins==int(rec['wins'])
    print('SV01',len(log),'account paths checked')
    check_outer(two,2);check_outer(three,3)
    with tempfile.TemporaryDirectory()as temp:
        page=Path(temp)/'board.html';board.build(one,two,three,page)
        if (H/'run').is_dir():assert calc.digest(page)==calc.digest(H/'catalog/SV01-SV03.html')
    print('VERIFIED')
if __name__=='__main__':main()

