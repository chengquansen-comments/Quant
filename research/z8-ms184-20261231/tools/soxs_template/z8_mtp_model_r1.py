"""Pair formation and nested decisions. No trading, system clock or external data access."""
from itertools import product
import numpy as np
from .z8_mtn_model import Limit,request
B='157T';P='168C'
short=(42,63,84);long=(168,210,252)
def label(i,j):return P if (i,j)==(1,2) else f'173S{short[i]}L{long[j]}'
nodes={label(i,j):(short[i],long[j])for i,j in product(range(3),range(3))}
blocks={f'173Q{i*2+j+1}':[label(i+a,j+b)for a,b in product((0,1),repeat=2)]for i,j in product(range(2),repeat=2)}
all9='174Mix'
members={k:[k]for k in nodes}|blocks|{all9:list(nodes)}
def allocation(key,values,gross,limit=.25):
    if key==B:return request(Limit(),np.array([values[63],0.,values[252]]),gross)
    def one(pair):
        a,b=nodes[pair]
        return request(Limit(limit,'confirm'),np.array([values[a],0.,values[b]]),gross)
    if key in nodes:return one(key)
    return np.mean([one(p)for p in members[key]],axis=0)

def windows(l,r):
    # Three next-block scores with a separate gap between each fit and validation.
    assert r-l>=756
    return [(l,j-21,j,j+126)for j in range(r-378,r,126)]
def outer(rolling):
    return [(j-777 if rolling else 0,j-21,j,j+126 if j<1281 else 1409)for j in range(777,1282,126)]
