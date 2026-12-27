"""Pure calculations for SV32. The aggregate is for display and reconciliation only."""
from math import fsum

def weather(now,prior,mode,weight):
    a,b=now
    olda,oldb=prior
    if mode=='first':return a,a if a>olda else 0.
    if mode=='second':return b,b if b>oldb else 0.
    if mode=='max':
        level=max(a,b)
        return level,level if level>max(olda,oldb) else 0.
    level=weight*a+(1-weight)*b
    if mode=='level':
        return level,level if level>weight*olda+(1-weight)*oldb else 0.
    # Combine new protection events once. A previous warning is not a fresh cut.
    return level,weight*(a if a>olda else 0.)+(1-weight)*(b if b>oldb else 0.)

def groups(children):
    # No crossing, instrument substitution, partial reallocation or early release of collateral.
    buckets={}
    for row in children:
        assert row['signal']<row['day']
        token=(row['day'],row['signal'],row['side'],row['reason'],row['asset'],row['leg'])
        if row['leg']!='short' or row['first']!=row['signal']:
            token=token+(row['index'],)
        buckets.setdefault(token,[]).append(row)
    out=[]
    for batch in buckets.values():
        a=batch[0]
        assert len(set(i['gauge'] for i in batch))==len(batch)
        out.append(dict(signal=a['signal'],day=a['day'],leg=a['leg'],asset=a['asset'],side=a['side'],reason=a['reason'],
          indexes='|'.join(str(q['index'])for q in batch),count=len(batch),
          filled=fsum(i['filled'] for i in batch),fee=fsum(i['fee'] for i in batch)))
    return out
