"""MS205N ex post failure analysis only. Never participates in ranking."""
from .z8_mty_fit import *
out=home/'12-rare'
K='205N'
def run():
    if sealed(out):return
    assert sealed(metrics)
    records=table(metrics,'events')
    def top(c):
        rows=pick(records,phase='actual',cost=c,mode='raw',ref=B,key=K,group='events')
        r=max(rows,key=lambda v:float(v['amount']))
        return [r['first'],r['end']]
    selected0={c:top(c)for c in costs}
    cases=['rawOff','sameLeverage','sameOff']
    freeze(out,[plan,matched,metrics],dict(parent=ids[K],ids={v:'Z8.MS205N-'+v+'@0.1.0'for v in cases},scope='事后反证。原倍率撤最大正贡献段。再用正式版配平倍率跑一次全路径，撤销相同一段。原持仓、资金与在途连续。按原倍率各成本自身非重叠事件分组，区间左闭右开。条件选择后不再排名。不计入支持证据。',removed=selected0))
    try:
        result=[]
        for c in costs:
            left,right=selected0[c]
            mask=[B if left<=d<right else K for d in dates]
            parent=path(c,K)
            for label in cases:
                raw=label=='rawOff'
                mode='raw' if raw else 'risk'
                alpha=scale(c,B,mode)
                v,_=sim(c,K,alpha,minute=False,route=mask if label.endswith('Off')else None)
                b=book(c,B,mode)
                l0=dates.index(left)
                if raw:np.testing.assert_allclose(v['nav'][:l0+1],parent['nav'][:l0+1],atol=1.e-8,rtol=1.e-10)
                if label=='sameLeverage':same=v
                if label=='sameOff':np.testing.assert_allclose(v['nav'][:l0+1],same['nav'][:l0+1],atol=1.e-8,rtol=1.e-10)
                if label.endswith('Off'):
                    f=v['allocationX'][l0-cut:dates.index(right)-cut]
                    np.testing.assert_array_equal(f[:,:,0],f[:,:,1])
                z.store(fp(out,c,label),**{s:v[s]for s in ['nav','cal','rows','order','allocationX','goal','core']})
                for ph in ['actual','dual','post','late']:
                    l,h0=phases[ph]
                    cash=(v['rows'][l:h0,:3]-b['rows'][l:h0,:3]).sum()*S
                    result.append(dict(key=K,cost=c,case=label,phase=ph,first=left,end=right,level=alpha,refDD=a.metric(b,b,l,h0)['dd'],net=cash,**a.metric(v,b,l,h0)))
                print(c,label,flush=True)
        csvout(out,'withdraw',result);end(out,observation=K,removed=selected0)
    except Exception:fail(out);raise
if __name__=='__main__':run()