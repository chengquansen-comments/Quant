"""Compare all position, return and settlement fields of SV42 with the same-clock SV33."""
from verify37 import *
def audit():
    root=R/'parity'
    o=load(root/'results.json')
    assert o['protocol_sha256']==sha(root/'protocol.json')
    for n,s in o['artifacts_sha256'].items():assert s==sha(root/n)
    aux,data=m.reader(root);meta=load(root/'protocol.json');base=meta['baseline']
    result=defaultdict(list)
    with np.load(R/'inside/paths.npz')as initial:
        lookup={(q['cost'],q['case']):str(q['i'])+'_' for q in load(R/'inside/index.json')if q['key']==base}
        for (c,k,t),a in data.items():
            if k==base:continue
            v=data[c,base,t];assert int(a['layout'])==int(v['layout'])==3
            start=0 if t=='early'else len(aux['dates'])-1301
            ds=aux['dates'].tolist()[start:];x=a['x'][start:,0];y=v['x'][start:,0]
            diff={}
            for f in ('x','exp','levels','flow','turn'):
                np.testing.assert_array_equal(v[f],initial[lookup[c,t]+f])
                diff[f]=np.max(abs(a[f]-v[f]))
            z=m.wealth(ds,x,y);b=m.wealth(ds,y,y)
            same=int(all(i==0 for i in diff.values()))
            hit=np.where(np.max(abs(a['x']-v['x']),axis=1)>1.e-10)[0]
            result['parity_check'].append(dict(cost=c,key=k,case=t,net=meta['variants'][k]['net'],equal=same,
                first_x=aux['dates'][hit[0]]if len(hit)else '',**diff,rel=z['relative'],dd=z['dd'],drop_points=b['dd']-z['dd'],
                portfolio='no early account'if t=='early'else 'identical inputs'if same else 'unverified'))
    return result
if __name__=='__main__':save(audit(),True)
