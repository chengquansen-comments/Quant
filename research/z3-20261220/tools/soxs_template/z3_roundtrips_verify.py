"""Verify all published records using Python's standard library only."""
from datetime import datetime
from pathlib import Path
from statistics import mean
import hashlib
import json

ROOT=Path(__file__).resolve().parents[2]/'data/local/soxs_template'
RUN=ROOT/'research/z3-roundtrips_20261221'


def check(path,h):
    assert hashlib.sha256(path.read_bytes()).hexdigest()==h,path


def read(name):
    return json.loads((RUN/name).read_bytes())


def verify():
    r,p,l,b=map(read,('results.json','protocol.json','ledger.json','original.json'))
    check(RUN/'protocol.json',r['protocol_sha256'])
    for name,h in r['artifacts_sha256'].items():
        check(RUN/name,h)
    check(Path(__file__).with_name('z3_roundtrips.py'),p['hashes']['tools/soxs_template/z3_roundtrips.py'])
    for c,paths in l['paths'].items():
        assert set(paths)==set(p['variants'])
        for v in b[c].values():
            assert abs(v['error'])<.001
            for t in v['rows']:
                assert abs(t['net']-(t['gross']-t['fees']+t['funding']))<.00001
                assert t['eligible']==bool(t['closed'] and t['opened'])
        for name,path in paths.items():
            s=r['scores'][c][name]
            nav=path['nav']
            assert len(nav)==len(l['dates'])==len(path['exposure'])
            assert min(nav)>0 and nav[0]==p['capital']
            end=-1
            profit=0
            returns=[]
            for t in path['rows']:
                fills=t['fills']
                assert fills[0][0]>end
                qty=0
                basis=0
                gross=0
                fees=0
                for stamp,n,price in fills:
                    assert stamp>=end and n and price>0
                    end=stamp
                    qty+=n
                    assert qty>=0
                    v=n*price*t['step']
                    gross-=v
                    fees+=abs(v)*p['costs'][c]
                    basis+=max(0,v)
                assert (qty==0)==t['closed']==t['eligible']
                assert abs(basis-t['basis'])<1e-6 and abs(fees-t['fees'])<1e-6
                assert 0<t['weight']<=.10
                assert abs((datetime.fromisoformat(t['end'])-datetime.fromisoformat(t['opened'])).total_seconds()/3600-t['hours'])<1e-8
                if t['closed']:
                    net=gross-fees+t['funding']
                    assert abs(net-t['net'])<1e-6
                    assert abs(net/t['basis']-t['r'])<1e-9
                    returns.append(net/t['basis'])
                profit+=t['net']
            assert abs(nav[-1]-nav[0]-profit)<1e-5
            k=s['trades']
            wins=[x for x in returns if x>0]
            losses=[x for x in returns if x<0]
            assert len(returns)==k['n'] and len(wins)==k['wins'] and len(losses)==k['losses']
            assert abs(mean(returns)-k['expectancy'])<1e-9
            assert abs(mean(wins)/-mean(losses)-k['payoff'])<1e-9
            assert abs(k['win']*k['avg_win']-(1-k['win'])*k['avg_loss']-k['expectancy'])<1e-9
            high=0
            dd=0
            for v in nav:
                high=max(v,high)
                dd=max(dd,1-v/high)
            assert abs(dd-s['drawdown'])<1e-9 and abs(s['calmar']*dd-s['cagr'])<1e-9
        print(c,len(paths),'variants verified')
    return p,r,l,b


if __name__=='__main__':
    verify()
    folder=ROOT/'backtest_catalog'
    manifest=json.loads((folder/(RUN.name+'.binding.json')).read_bytes())
    for file,h in manifest['inputs'].items():
        check(RUN/file,h)
    check(folder/(RUN.name+'.html'),manifest['report'])
    check(Path(__file__).with_name('z3_roundtrips_report.py'),manifest['generator'])
    print('report verified')
