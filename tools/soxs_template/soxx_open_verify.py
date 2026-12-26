"""Offline verification of the distributed derived series. Python standard library only."""
from datetime import date
from hashlib import sha256
import json
from math import isclose, isfinite
from pathlib import Path


RUN = 'soxx-open-leaders-v010-r2_20261226'
PROJECT = Path(__file__).resolve().parents[2]
ROOT = PROJECT / 'data/local/soxs_template'
DATA = ROOT / 'research' / RUN
CATALOG = ROOT / 'backtest_catalog' / RUN


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def same(a, b):
    check(isclose(a, b, abs_tol=1e-7, rel_tol=1e-10), f'{a} != {b}')


def verify():
    record = read(CATALOG/'backtest_record.json')
    result = read(DATA/'results.json')
    protocol = read(DATA/'protocol.json')
    check(record['run_id']==RUN and record['artifacts_sha256']['protocol.json']
          == result['protocol_sha256'], 'protocol binding')
    for entries in (record['artifacts_sha256'], result['artifacts_sha256']):
        for name, sha in entries.items():
            check(sha256((DATA/name).read_bytes()).hexdigest()==sha, name)
    for name, sha in protocol['code_sha256'].items():
        if name.startswith('soxx_open_'):
            check(sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==sha, name)
    curves = read(DATA/'curves.json')
    books = read(DATA/'ledger.json')
    days = curves['days']
    cut = days.index(curves['split'])
    check(days==sorted(set(days)) and len(days)==1125 and cut==1042, 'daily calendar')
    n = 0
    for cost, paths in curves['paths'].items():
        for k, values in paths.items():
            check(len(values)==len(days) and all(isfinite(x) and x>0 for x in values), k)
            same(values[0],100000)
            section = 'results'
            label = k
            if k in ('cash','j01','replaced') or k.startswith('combo_'):
                section = 'attribution'
                label = 'leaders' if k=='replaced' else k.removeprefix('combo_')
            for window, i, j in [('full',0,cut),('contracts',cut,len(days)-1),('extended',0,len(days)-1)]:
                row = result[section][cost][window][label]
                years = (date.fromisoformat(days[j])-date.fromisoformat(days[i])).days/365.25
                factor = values[j]/values[i]
                peak = values[i]
                dd = 0.
                for amount in values[i:j+1]:
                    peak = max(peak, amount)
                    dd = max(dd, 1-amount/peak)
                same(row['total'],factor-1)
                same(row['cagr'],factor**(1/years)-1)
                same(row['drawdown'],dd)
                same(row['final_equity'],factor*100000)
                if section=='attribution':
                    same(sum(row['contributions']),100000*(factor-1))
                n += 1
        book = books[cost]
        check([r['day'] for r in book['rows']]==days[1:], 'daily sleeve ledger')
        for i, r in enumerate(book['rows']):
            same(paths['leaders'][i+1], r['nav'])
            same(r['nav']-paths['leaders'][i], r['pnl']-r['fee']-r['interest'])
            same(r['nav']-r['cash'],r['gross']*r['nav'])
        check(all(o['signal'] < o['day'] for o in book['orders']), 'decision time')
        for key, label in [('leaders','replaced'),('cash','cash'),('j01','j01')]:
            pair = book['portfolio'][key]
            check(pair['nav']==paths[label], label)
            for i, legs in enumerate(pair['legs']):
                same(sum(legs), pair['nav'][i+1]-pair['nav'][i])
    print(f'OK: {n} path/window metrics, two cost ledgers, code and artifact fingerprints')


if __name__=='__main__':
    verify()
