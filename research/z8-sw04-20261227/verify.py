"""Verify SW04 with Python 3.10+ and NumPy. No network or trading credentials."""
from pathlib import Path
import json,io,csv,math,hashlib,tempfile
import numpy as np
import account as a
import dashboard as view
HOME=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_bytes())
def csvrows(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def verify():
    delivery=(HOME/'run').is_dir()
    folder=HOME/'run' if delivery else HOME.parents[1]/'data/local/soxs_template/research/z8-sw04_20261227'
    cfg=load(folder/'protocol.json')
    res=load(folder/'results.json')
    assert res['protocol_sha256']==sha(folder/'protocol.json')
    if delivery:
        for n,h in load(HOME/'manifest.json').items():assert sha(HOME/n)==h,n
    for n,h in res['artifacts_sha256'].items():assert sha(folder/n)==h,n
    for n,h in {**cfg['data_visibility']['sw04'],**res['results']['audit']}.items():assert sha(HOME/n)==h,n
    assert sha(Path(a.m.__file__))==cfg['data_visibility']['inputs']['measure.py']
    aux,data=a.read(folder)
    assert len(data)==res['results']['paths']
    tables=a.book_tables(aux,data)
    for name,values in tables.items():
        records=csvrows(folder/(name+'.csv'))
        assert len(records)==len(values)
        for i,(rec,obj)in enumerate(zip(records,values)):
            for k,v in obj.items():
                if v is None:assert rec[k]==''
                elif str(v)!=rec[k]:
                    assert math.isclose(float(rec[k]),float(v),rel_tol=2e-9,abs_tol=1e-9),(name,i,k)
        print('OK',name,len(values))
    for c in ('main','stress'):
        nav=lambda k,t='normal':data[c,k,t]['nav']
        d=np.log(nav(a.K)/nav(a.J))
        ev=cfg['parameters']['events']
        logged=[float(x['log_effect'])for x in csvrows(folder/'rb_events.csv')if x['cost']==c]
        np.testing.assert_allclose(logged,[d[h]-d[l]for l,h in ev],atol=1e-10)
        for item in csvrows(folder/'rb_windows.csv'):
            if item['cost']!=c:continue
            length=int(item['width']);wins=0
            start=(len(d)-1)%length if item['side']=='tail' else 0
            for l in range(start,len(d)-length,length):
                h=l+length
                days=(a.m.date.fromisoformat(aux['dates'][h])-a.m.date.fromisoformat(aux['dates'][l])).days
                def score(v):return ((v[h]/v[l])**(365.25/days)-1)/a.m.maxdd(v[l:h+1])
                wins+=int(score(nav(a.K))>score(nav(a.J))+1.e-10)
            assert wins==int(item['wins'])
        for label in ('walk','roll'):
            np.testing.assert_allclose(nav(a.K,label)[:632],nav(a.J)[:632],atol=1e-7)
        # Verify new entry eligibility and the absence of signal carry-over from the incumbent.
        tally=0;last=-1
        for t,(j,s,weak,z,u,v) in enumerate(aux['watch'][:-1]):
            if j<0 or j!=last:tally=0
            if j>=0:assert j!=aux['incumbent'][t]
            tally=tally+1 if j>=0 and z>0 else 0
            assert s==tally
            last=j
    with tempfile.TemporaryDirectory()as tmp:
        path=Path(tmp)/'test.html'
        view.build(folder,path)
        if delivery:assert sha(path)==sha(HOME/'catalog/SW04.html')
    print('VERIFIED',len(data),'paths')
if __name__=='__main__':verify()

