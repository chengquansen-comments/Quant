"""Offline verification of the Z3-ST publication. Uses only Python 3 standard library."""
import hashlib
import json
import math
from pathlib import Path

root = Path(__file__).resolve().parents[2]
home = root / 'data/local/soxs_template'
base = 'Z3.73-20@0.1.0'


def read(file):
    return json.loads(file.read_bytes())


def check(file, expected):
    assert hashlib.sha256(file.read_bytes()).hexdigest() == expected, file


def verify():
    curves = {}
    for name in ('audit','pacing','bounded'):
        key='z3-st-'+name+'_20261221'
        folder=home/'research'/key
        cat=home/'backtest_catalog'
        binding=read(cat/(key+'.binding.json'))
        check(cat/(key+'.html'), binding['report'])
        check(Path(__file__).with_name('z3_st_report.py'),binding['generator'])
        res=read(folder/'results.json')
        check(folder/'protocol.json',res['protocol_sha256'])
        for files in (res['artifacts_sha256'],binding['files']):
            for file,h in files.items():
                check(folder/file,h)
        p=read(folder/'protocol.json')
        assert p['baseline']==res['baseline']==base and p['strategy_id']==res['strategy_id']
        for rel,h in p['hashes'].items():
            if (root/rel).exists():
                check(root/rel,h)
        l=read(folder/'ledger.json')
        if name=='audit':
            for c in ('main','stress'):
                assert len(l[c]['crypto'])==98 and len(l[c]['weather'])==38
                assert l[c]['max_error']<1e-6
                for r in l[c]['crypto']:
                    if r['path']:
                        assert len(r['path'])==5
                        for v in r['path']:
                            assert abs(v['gross']-v['fees']+v['funding']-v['net'])<1e-6
        else:
            assert len(l['groups'])==19
            for c,paths in l['paths'].items():
                assert paths[base]['nav']==curves.setdefault(c,paths[base]['nav'])
                assert read(folder/(c+'.json'))['ledger']==paths
                assert set(paths)==set(p['variants'])|{base}
                for k,v in paths.items():
                    nav=v['nav']
                    peak=nav[0]
                    dd=0.
                    assert len(nav)==1301 and min(nav)>0
                    for y in nav:
                        peak=max(y,peak)
                        dd=max(dd,1-y/peak)
                    m=res['scores'][c][k]['normal']
                    assert abs(m['drawdown']-dd)<1e-10 and abs(m['cagr']/dd-m['calmar'])<1e-9
                    if k in p['centers']:
                        info=res['details'][k][c]
                        x=math.log(nav[-1]/paths[base]['nav'][-1])
                        assert abs(x-sum(info['events'].values())-info['residual'])<1e-9
                        assert res['gates'][k]['status']=='未通过'
            if name=='bounded':
                assert len(res['cumulative']['names'])==12
        print(key,'OK')


if __name__=='__main__':
    verify()
