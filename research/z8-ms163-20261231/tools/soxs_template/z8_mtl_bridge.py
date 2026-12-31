"""MS162 supplementary accounting. No strategy changes."""
from .z8_mtl_audit import *
from .z8_mtl_stress import various
from . import z8_mtg_review_r1 as earlier
bridge=home/'07-bridge'
def run():
    if check(bridge):return
    assert check(review)
    assert digest(earlier.summary/'protocol.json')=='f584f917b94e1c04d0587d27a16c2f04cfb4d5e4a82b04434a5fa04c8f176e8a'
    freeze(bridge,'162-bridge',[review,earlier.summary],dict(rule='事后补充口径复核。1.3倍仅并列四个有分钟上界的同情景，1.5倍固定本金保留六项。按成交与费用后日收益拆解撤两次的差额。无新增交易版本，不重选。'))
    try:
        t=defaultdict(list)
        common=['normal','half','half3','stuck']
        for c in costs:
            for k in mainkeys:
                pm=[];heavy=[];mild=[]
                for sc in stages:
                    if k=='E':x,m=earlier.case(c,k,sc)
                    else:x,m=various(c,k,sc,'risk')
                    v=dict(x,nav=x['nav'][cut:])
                    mild.append(pair.sheet(v,1.1)['fixed'])
                    heavy.append(pair.sheet(v,1.5)['fixed'])
                    if sc not in common:continue
                    a0,seq=downside(x,m)
                    if k=='E':
                        rec=only(table(earlier.summary,'stress'),phase='full',cost=c,case=sc,key='E')
                        assert abs(float(rec['pressurePeak'])-max(seq))<1.e-9
                    pm.append(seq)
                p1,p2,p3=map(lambda x:np.max(x,axis=0),(mild,pm,heavy))
                for arr in [p1,p2,p3]:assert len(arr)==1300
                if k=='E':n=only(table(earlier.summary,'severe'),cost=c,key='E')['fixedHits']
                else:n=only(table(review,'pressure_union'),series='risk',scope='standard',cost=c,key=k)['heavy']
                assert sum(p3>=1.)==int(n)
                for ph in ('pre','post','full'):
                    l,r=segments[ph];ix=slice(max(l-cut,0),r-cut)
                    t['capacity'].append(dict(key=k,cost=c,phase=ph,mildPeak=max(p1[ix]),mildHits=sum(p1[ix]>=1.),peak=max(p2[ix]),hits=sum(p2[ix]>=1.),heavy=sum(p3[ix]>=1.),severe=max(p3[ix])))
                for j,(u,v,w) in enumerate(zip(p1,p2,p3)):t['joint'].append(dict(key=k,cost=c,day=dates[cut+j],fixed11=u,all13=v,fixed15=w))
            on=path_at(c,'157T');off=path_at(c,'158D12')
            changes=(on['rows'][:,:3]-off['rows'][:,:3])*S
            assert abs(changes[:dates.index('2026-05-12')]).max()<1.e-5
            for i in range(dates.index('2026-05-12'),N):
                a,b,d=changes[i]
                t['paired'].append(dict(cost=c,day=dates[i+1],crypto=a,semi=b,third=d,total=a+b+d,returnOn=on['nav'][i+1]/on['nav'][i]-1,returnOff=off['nav'][i+1]/off['nav'][i]-1,relative=on['nav'][i+1]/off['nav'][i+1]-1))
            np.testing.assert_allclose(changes.sum(0),[-float(only(both(may,'results'),cost=c,key='157T',ref='157T',series='risk',case='158D12',phase='full')[a]) for a in ['deltaCoin','deltaSemi','deltaThird']],atol=1.e-5)
        for tag,a in t.items():save(bridge,tag,a)
        end(bridge,'1.3 倍只在四个分钟完整场景按日合并。1.1 与 1.5 倍固定本金在六情景按日合并。',selected='157T')
    except Exception as e:failed(bridge,e);raise
if __name__=='__main__':run()
