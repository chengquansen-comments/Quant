"""Run python -B verify.py in this release. Only the Python standard library is needed."""
from pathlib import Path
import csv, hashlib, json, math
here=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def close(a,b):return math.isclose(a,b,abs_tol=1.e-7,rel_tol=1.e-10)
def verify(file):
    if not __debug__:raise ValueError('Run without -O')
    for path,h in read(file('manifest.json')).items():assert sha(file(path))==h,path
    base='data/local/soxs_template/research_champions/'
    pointer=file(base+'active_jlr96.json')
    a=read(pointer);idx=read(file(base+'active_three_sleeve_baseline.json'))
    assert sha(pointer)==idx['pointer_sha256']
    record=file(base+a['record']);assert sha(record)==a['sha256']
    r=read(record);id='Z8.JLR96@0.1.0'
    for obj in (a,idx,r):
        assert obj['strategy']==id and obj['status']=='USER_DESIGNATED_OFFICIAL_READ_ONLY'
        assert obj['read_only'] and not obj['orders_enabled'] and not obj['auto_promote']
    assert not r['validation']['passed'] and r['parameters']['net_obligation']
    assert r['parameters']['spec']==['two','guarded','boost',True,False,12,.95,'admit',True]
    prefix=base+'jlr96-v0.1.0/'
    h=read(file(prefix+'history.json'));assert sha(file(prefix+'history.json'))==r['evidence']['history']
    for n,f in r['evidence']['inputs'].items():assert sha(file(prefix+n))==f
    for c in ('main','stress'):
        frames=read(file(prefix+c+'-inputs.json'))['frames']
        records=read(file(prefix+c+'-proof.json'))['paths']
        assert len(records)==7 and all(q['cost']==c and q['n']==(94 if q['case']=='native'else 1300) for q in records)
        tables=[]
        for name in ('crypto','v7','third'):
            sleeve=idx['sleeves'][name]
            assert sleeve['strategy']==id and all(sleeve[k]==v for k,v in r['parameters']['sleeves'][name].items())
            entry=sleeve['archive'][c];path=file(base+entry['path'])
            assert sha(path)==entry['sha256']==h['reports'][path.name]
            with path.open(encoding='utf-8-sig')as stream:tables.append(list(csv.DictReader(stream)))
        assert {len(g)for g in tables+[frames]}=={1300}
        nav=1.;last='2021-10-06'
        for i,(crypto,v7,third,frame)in enumerate(zip(*tables,frames)):
            group=(crypto,v7,third)
            assert all(q['cost']==c and q['strategy']==id and q['decision']==last and q['settlement']==crypto['settlement'] for q in group)
            assert all(q['basket']==('pre'if i<982 else 'post')for q in group)
            assert frame['day']==last and (i!=982 or last=='2025-09-05')
            amount=sum(float(q['net_usdt'])for q in group)
            assert all(close(float(q['portfolio_net_usdt']),amount)for q in group)
            assert close(sum(float(q['contribution'])for q in group),amount/75000)
            nav*=1.+amount/75000
            assert all(close(nav,float(q['portfolio_index']))for q in group)
            assert float(third['reserve'])+1e-9>=float(third['old'])
            if i:
                for name in ('SOXS','SOXL','SPY'):
                    assert close(float(v7[name+'_prior']),float(tables[1][i-1][name+'_next']))
            last=crypto['settlement']
        assert last=='2026-12-10'
        assert close(nav**(365.25/1891)-1,h['summaries'][c+'-all']['cagr'])
    print('JLR96 | 3 sleeves | 14 replay records | 2600 reconciled historical decisions | no orders')
if __name__=='__main__':verify(lambda p:here/p)
