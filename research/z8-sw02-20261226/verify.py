"""Portable verification from Git bytes. Never access account data."""
from pathlib import Path
import hashlib, json, csv, math, sys, types, tempfile
import numpy as np
import measure, final_board as board
root=Path(__file__).resolve().parent
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def rows(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def verify(folder,cash):
    cfg=read(folder/'protocol.json');rec=read(folder/'results.json')
    assert rec['protocol_sha256']==digest(folder/'protocol.json')
    for name,h in rec['artifacts_sha256'].items():assert digest(folder/name)==h,name
    aux,data=measure.getdata(folder)
    primary=rec['results']['primary']
    m=types.FunctionType(measure.summarize.__code__,dict(vars(measure),CASH=cash))
    tables=m(aux,data,primary,None)
    for name,items in tables.items():
        saved=rows(folder/(name+'.csv'))
        assert len(saved)==len(items)
        for row,ref in zip(items,saved):
            for k,v in row.items():
                f=ref[k]
                if v is None:assert not f
                elif str(v)!=f:assert math.isclose(float(v),float(f),rel_tol=2e-10,abs_tol=1.e-9),(name,k,v,f)
    assert len(data)==rec['results']['replays']
    for c in ('main','stress'):
        for k,b in [(primary,cash),(measure.BASE,measure.J0)]:
            for mode in ('native','fixed'):
                v,w=(data[c,j,mode] for j in (k,b))
                np.testing.assert_allclose(v['target'],w['target'],atol=1e-8)
                np.testing.assert_allclose(v['held'],w['held'],atol=1e-8)
                np.testing.assert_allclose(v['legs'][:,:2],w['legs'][:,:2],atol=1.e-8)
        d=np.log(data[c,primary,'normal']['nav']/data[c,measure.BASE,'normal']['nav'])
        groups=cfg['parameters']['events']
        effect=[d[j]-d[i]for i,j in groups]
        actual=[float(r['log_effect']) for r in rows(folder/'rb_events.csv')if r['cost']==c]
        np.testing.assert_allclose(actual,effect,atol=1.e-9)
        for width in [126,252]:
            for side in ['head','tail']:
                a=data[c,primary,'normal']['nav'];b=data[c,measure.BASE,'normal']['nav']
                start=(len(a)-1)%width if side=='tail' else 0
                wins=0
                for lo in range(start,len(a)-width,width):
                    high=lo+width
                    days=(measure.date.fromisoformat(aux['dates'][high])-measure.date.fromisoformat(aux['dates'][lo])).days
                    def score(nav):
                        return ((nav[high]/nav[lo])**(365.25/days)-1)/measure.maxdd(nav[lo:high+1])
                    wins+=score(a)>score(b)+1.e-10
                row=next(r for r in rows(folder/'rb_windows.csv')if r['cost']==c and int(r['width'])==width and r['side']==side)
                assert wins==int(row['wins'])
    print('Verified',primary,len(data),'paths',sum(map(len,tables.values())),'measurements')
if __name__=='__main__':
    a,b=root/'run02',root/'run03'
    if not a.exists():
        base=root.parents[1]/'data/local/soxs_template/research'
        a=base/'z8-sw02-r2_20261226';b=base/'z8-sw03_20261226'
    if (root/'manifest.json').exists() and (root/'run02').exists():
        for n,h in read(root/'manifest.json').items():assert digest(root/n)==h,n
    c=root/'initial03' if (root/'initial03').exists() else b
    if not (root/'run02').exists():b=base/'z8-sw03-fix_20261226'
    verify(a,measure.CASH);verify(c,'Z8.SW03-cash@0.1.0');verify(b,'Z8.SW03-cash@0.1.1')
    with tempfile.TemporaryDirectory()as tmp:
        output=Path(tmp)/'dashboard.html'
        board.build(a,b,output)
        if (root/'catalog').exists():assert digest(output)==digest(root/'catalog/SW02-SW03.html')
    print('OK')

