"""Standalone RT2 publication check. No broker or market data access."""
from datetime import datetime
from statistics import mean
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
HOME=ROOT/'data/local/soxs_template'
RUN=HOME/'research/z3-rt2_20261221'
CHECK=HOME/'research/z3-rt2-check_20261221'


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(folder):
    protocol,result,ledger=[read(folder/n) for n in ('protocol.json','results.json','ledger.json')]
    assert result['protocol_sha256']==sha(folder/'protocol.json')
    assert result['artifacts_sha256']['ledger.json']==sha(folder/'ledger.json')
    for file,h in protocol['hashes'].items():
        if file.startswith('tools/soxs_template/z3_rt2') or '/z3-rt2_' in file:
            assert sha(ROOT/file)==h
    scores=result.get('scores',result.get('delay'))
    for c,paths in ledger['paths'].items():
        assert set(paths)==set(protocol['variants'])
        for k,path in paths.items():
            s=scores[c][k]
            nav=path['nav']
            assert len(nav)==len(ledger['dates'])==len(path['exposure'])
            assert nav[0]==protocol['capital'] and min(nav)>0
            returns=[]
            hours=[]
            gain=0.
            end=-1
            last=.75
            n=protocol['variants'][k][-1]
            for v in path['rows']:
                qty=0
                gross=cost=basis=0.
                assert v['fills'][0][0]>end and v['rule']==k
                for minute,lots,px in v['fills']:
                    assert minute>=end and lots and px>0
                    end=minute
                    qty+=lots
                    assert qty>=0
                    notional=lots*v['step']*px
                    basis+=max(0,notional)
                    gross-=notional
                    cost+=abs(notional)*protocol['costs'][c]
                assert abs(cost-v['fees'])<1e-6 and abs(basis-v['basis'])<1e-6
                assert 0<v['weight']<=.10 and (qty==0)==v['eligible']==v['closed']
                duration=(datetime.fromisoformat(v['end'])-datetime.fromisoformat(v['opened'])).total_seconds()/3600
                assert abs(v['hours']-duration)<1e-8
                if n:
                    assert .5<=v['factor']<=1 and abs(v['factor']-last)<=.125
                    last=v['factor']
                if v['closed']:
                    net=gross-cost+v['funding']
                    assert abs(net-v['net'])<1e-6
                    returns.append(net/basis)
                    hours.append(duration)
                gain+=v['net']
            t=s['trades']
            w=[y for y in returns if y>0]
            loss=[-y for y in returns if y<0]
            assert len(returns)==t['n'] and len(w)==t['wins'] and len(loss)==t['losses']
            assert abs(mean(returns)-t['expectancy'])<1e-8
            assert abs(mean(w)/mean(loss)-t['payoff'])<1e-8
            assert abs(mean(hours)-t['hours'])<1e-8
            if 'quality' in s:
                assert s['quality']==(len(w)*2>=len(returns) and mean(w)/mean(loss)>=1.8 and 72<=mean(hours)<=120)
            assert abs(nav[-1]-nav[0]-gain)<1e-5
            high=dd=0
            for v in nav:
                high=max(high,v)
                dd=max(dd,1-v/high)
            assert abs(dd-s['drawdown'])<1e-10 and abs(dd*s['calmar']-s['cagr'])<1e-9
        print(folder.name,c,len(paths),'verified')
    return protocol,result,ledger


if __name__=='__main__':
    for folder in (RUN,CHECK):
        verify(folder)
        cat=HOME/'backtest_catalog'
        b=read(cat/(folder.name+'.binding.json'))
        for file,h in b['inputs'].items():
            assert sha(folder/file)==h
        assert b['report']==sha(cat/(folder.name+'.html'))
        assert b['generator']==sha(Path(__file__).with_name('z3_rt2_report.py'))
    print('bindings verified')
