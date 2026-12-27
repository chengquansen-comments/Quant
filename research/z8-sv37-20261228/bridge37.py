"""Link to the original SV33 archive. Read-only reference checks, no ranking."""
from verify37 import *
def run():
    out=defaultdict(list)
    for original,new in [('inside-r3','inside'),('portfolio','portfolio')]:
        old=R.parent/'z8-sv33_20261228'/original
        if not (old/'results.json').exists():old=D.with_name('z8-sv33-20261228')/original
        source=load(old/'results.json')
        for n,h in [('protocol.json',source['protocol_sha256']),*source['artifacts_sha256'].items()]:
            assert sha(old/n)==h
        sl=new=='inside'
        def key(s):return 'Z8.SV'+s+('' if sl else '-J01')+'@0.1.0'
        def idx(p):return {(q['cost'],q['key'],q['case']):str(q['i'])+'_'for q in load(p/'index.json')}
        i,j=idx(old),idx(R/new)
        with np.load(old/'paths.npz')as x,np.load(R/new/'paths.npz')as y:
            for c in ['main','stress']:
                base='33-compact'
                for a,b in [(base,base),('34-noSahm',base),('34-noRegimeRestore',base),('35-clean',base),('34-noShallow','37-restore'),('34-noLow','37-outer')]:
                    scenes=[t for cc,k,t in i if cc==c and k==key(a)and (cc,key(b),t) in j and (a==base or t=='normal')]
                    assert 'normal'in scenes
                    for tag in scenes:
                        cols=('x','exp','flow','levels') if sl else ('nav','cal','book','target','legs','held','fees','filled')
                        diffs={n:np.max(abs(x[i[c,key(a),tag]+n]-y[j[c,key(b),tag]+n]))for n in cols}
                        same=all(v==0 for v in diffs.values())
                        if tag in ('normal','fixed','native')and a==base:assert same
                        out['bridge_'+new].append(dict(cost=c,previous=key(a),current=key(b),case=tag,equal=int(same),**diffs))
    return out
if __name__=='__main__':save(run(),True)
