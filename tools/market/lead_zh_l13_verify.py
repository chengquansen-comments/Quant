"""Offline integrity and arithmetic checks for L1.3. Standard library only."""
from pathlib import Path
import hashlib,json
from statistics import mean
from datetime import datetime

ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'data/local/lead_zh_20261223/l13'
PAIR=D.with_name('l13_pairs')


def read(f):
    return json.loads(f.read_bytes())


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def verify():
    raw={}
    for folder in (D,PAIR):
        p,r,l=[read(folder/f'{n}.json') for n in ('protocol','results','ledger')]
        assert sha(folder/'protocol.json')==r['protocol_sha256']
        assert sha(folder/'ledger.json')==r['artifacts_sha256']['ledger.json']
        assert p['strategy_id']==r['strategy_id'] and p['strategy_version']==r['strategy_version']
        if folder==D:
            for script,h in p['scripts'].items():
                assert sha(Path(__file__).with_name(script))==h
            groups={name:[t for t in l if t['method']==name] for name in r['alerts']}
            data=(p,r,l)
        else:
            assert p['parent']==sha(D/'results.json')
            assert sha(Path(__file__).with_name('lead_zh_l13_pairs.py'))==p['code_sha256']
            assert len(l)==90
            groups=l
        for name,book in groups.items():
            last=-100
            for row in book:
                assert row['t']-last>=18 and len(set(row['leaders']))==2
                last=row['t']
                assert max(row['rise'])>=.01 and min(row['rise'])>=.005 and min(row['rise'])>row['basket']
                if 'i' in row:
                    assert 1<=row['i']-row['t']<=8
                    assert (datetime.fromisoformat(row['confirmed'])-datetime.fromisoformat(row['oi_at'])).total_seconds()==300
                    assert row['points']==sum([min(row['active'])>=.55,mean(row['oi'])>0,row['breadth']>=4,min(row['held'])>=0,row['compression']<1])
                for label in ('trade','late','chase','late_chase'):
                    if label not in row:
                        continue
                    trade=row[label]
                    gross=mean(trade['asset'])
                    assert abs(trade['gross']-gross)<1e-10
                    for n in (10,30):
                        assert abs(trade[f'net{n}']-gross+(2+gross)*n/10000+trade['funding'])<1e-10
            if folder==PAIR:
                ts=[t for t in book if t.get('points',0)>=4]
                for field,m in [('net10','net'),('net30','stress')]:
                    q=r['pairs'][name][m]
                    assert len(ts)==q['n']
                    if ts:
                        assert abs(mean(t['trade'][field] for t in ts)-q['mean'])<1e-10
        if folder==D:
            for key,u in r['results'].items():
                if key=='chase':
                    group=groups['raw']
                else:
                    name,n=key.split('-')
                    group=[v for v in groups[name] if v.get('points',-1)>=int(n)]
                label='chase' if key=='chase' else 'trade'
                for field in ('net10','net30','gross'):
                    x=[t[label][field] for t in group]
                    q=u[field]
                    assert len(x)==q['n']
                    assert abs(mean(x)-q['mean'])<1e-10 and abs(mean(t>0 for t in x)-q['win'])<1e-10
                    assert abs(mean(sorted(x)[:-2])-q['omit2'])<1e-10
            for k,table in r['pairs'].items():
                for row in table['changes']:
                    assert abs(row['dynamic']-row['raw']-row['difference'])<1e-10
            raw=groups['fixed']
        else:
            assert [v['t'] for v in raw]==[v['t'] for v in groups['ZEC-HYPE']]
            for k,value in r['pairs']['ZEC-HYPE']['net'].items():
                target=data[1]['results']['fixed-4']['net10'][k]
                assert value==target or abs(value-target)<1e-12
        print(folder.name,'verified',len(groups),'groups')
    return (*data,r['pairs'])


if __name__=='__main__':
    verify()
    for k,h in read(D/'binding.json').items():
        assert sha(D/k)==h
    print('publication verified')
