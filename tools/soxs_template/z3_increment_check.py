"""Perturb targets after each decision cutoff without moving the frozen execution book."""
import numpy as np
from . import z3_increment as s


def run():
    books=s.read_json(s.z.pool.source.RUN/'ledger.json')
    old=s.read_json(s.z.pool.source.OLD)
    tail=s.read_json(s.z.pool.source.TAIL)['scenario']
    tests=0
    for cost,b in books.items():
        for lag in (1,2):
            ctx=s.g.reconstruct(b,cost,old[cost],tail[cost],lag)
            for key in s.CASES:
                if key[3:5] not in ('16','17'):
                    continue
                def path(inputs):
                    return s.replay(b,inputs,s.g.tiers(),100000,key,lag)[3]
                ref=path(ctx)
                for date in ('2024-02-29','2025-05-23','2025-07-14','2025-07-24','2025-07-30'):
                    i=b['dates'].index(date)
                    alt=list(ctx)
                    alt[3]=ctx[3].copy()
                    alt[3][i-lag+1:]=0
                    np.testing.assert_allclose(path(alt)[:i+1],ref[:i+1],rtol=0,atol=1e-12)
                    tests+=1
    print(tests,'target cutoff checks passed')


if __name__=='__main__':
    run()

