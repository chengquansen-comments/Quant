"""Costed constant multiplier check on the exact post-warm-up dates."""
import numpy as np
from tools.data_center.storage import atomic_write,canonical
from . import z3_competition as z


def run():
    z.pool.shared.old.verified(z.RUN)
    ledger=z.read_json(z.RUN/'ledger.json')
    books=z.read_json(z.pool.source.RUN/'ledger.json')
    results={}
    for c,book in books.items():
        data=z.pool.features(book)
        dates=data[0]
        gross=(abs(data[3]).sum(axis=2)*np.repeat(book['shares'],4,axis=1)).sum(axis=1)
        base=np.array(book['base'])
        results[c]={}
        for name,row in ledger['paths'][c].items():
            if not name.startswith('Z3.05-'):
                continue
            nav=np.array(row['nav'])
            observed=np.array(row['gross'])
            assert np.all(observed-gross<z.CASES[name][1]+1e-10)
            assert np.allclose(nav[:61],base[:61])
            boost=(observed.sum()-gross.sum())/gross[61:].sum()
            tilt=np.zeros_like(row['tilts'])
            tilt[61:]=boost
            curve,nominal,turnover=z.drift.replay(book,data,tilt,z.x.Z1.FEES[c],True)
            np.testing.assert_allclose(nominal.mean(),observed.mean(),atol=1e-11)
            results[c][name]=dict(factor=float(1+boost),gross=float(nominal.mean()),
                constant=z.stats(dates,curve,base),relative_to_constant=float(nav[-1]/curve[-1]-1),
                costs=float(turnover.sum()*z.x.Z1.FEES[c]))
            a=results[c][name]
            print(c,name,*[round(v,6) for v in (a['factor'],a['constant']['cagr'],a['constant']['drawdown'],a['constant']['calmar'],a['relative_to_constant'])])
    atomic_write(z.RUN/'matched_check.json',canonical(results))


if __name__=='__main__':
    run()
