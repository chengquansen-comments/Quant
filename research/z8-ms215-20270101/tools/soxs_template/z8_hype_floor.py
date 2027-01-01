"""Minimum four-cell check for Z8 HYPE-era comparisons. No selection or trading."""
from math import isfinite
from itertools import product

VERSION='z8-hype-floor@1.0.0'
CELLS=tuple(product(('raw','risk'),('main','stress')))
def evaluate(rows,*,start,end,count,reference,matched):
    """Aligned net wealth ratios, common-close Calmar and calendar drawdowns.
    The caller must verify coverage and continuity on the locked portfolio paths.
    """
    if not (start<end and count>0 and reference):raise ValueError('区间或基准无效')
    evidence=[]
    for mode,cost in CELLS:
        found=[r for r in rows if r['mode']==mode and r['cost']==cost]
        q=dict(mode=mode,cost=cost)
        if len(found)!=1:
            q.update(status='证据不足',reasons='记录缺失或重复')
        else:
            v=found[0]
            try:
                valid=(v['ref']==reference and v['first']==start and v['end']==end and v['n']==count
                       and (mode=='raw' or matched.get(cost) is True))
                x,y,a,b,d,e=(float(v[f]) for f in ('multiple','refMultiple','calmar','refCM','dd','refDD'))
                valid=valid and all(isfinite(j)for j in (x,y,a,b,d,e))and min(x,y)>0 and 0<=d<=1 and 0<=e<=1
            except (ValueError,TypeError,KeyError,OverflowError):
                valid=False
            if valid:
                fail=[title for bad,title in [(x<y,'终值'),(a<b,'Calmar'),(d>e,'日历回撤')]if bad]
                q.update(status='未通过'if fail else'通过',reasons='、'.join(fail),relative=x/y-1.,calmar=a,refCM=b,cm_delta=a-b,dd=d,refDD=e,dd_delta=d-e)
            else:q.update(status='证据不足',reasons='区间、参照、风险匹配或指标无效')
        evidence.append(q)
    states=[v['status']for v in evidence]
    verdict='未通过'if '未通过'in states else '证据不足'if '证据不足'in states else '通过'
    return verdict,evidence
