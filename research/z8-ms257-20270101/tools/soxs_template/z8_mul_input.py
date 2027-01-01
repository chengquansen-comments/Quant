"""Rehydrate only frozen daily members and validate their timings and conservation."""
from .z8_mul_protocol import *
def collect(c):
    navs=readrows(prev/'07-metrics/nav.csv')
    days=[q['day'] for q in select(navs,cost=c,key=B,mode='raw')]
    ix=np.array([(date.fromisoformat(d)-date.fromisoformat(days[0])).days for d in days])
    for name,(a,b)in phase.items():assert [days[a],days[b],b-a]==windows[name]
    assert len(ix)==N+1 and min(np.diff(ix))==1
    w=loadz(coverage/(c+'.npz'))
    out=dict(days=days,ix=ix,evidence=w['evidence'],history=w['history'])
    assert abs(w['evidence'][:,:,0]-w['evidence'][:,:,1:4].sum(2)).max()<1e-10
    fields=['cal','nav','rows','turn','goal','third','assets']
    sums=[];blocks={}
    for m in ('raw','risk'):
        for k in anchors:
            with np.load(path(c,k,m),allow_pickle=False)as x:
                v={f:x[f]for f in fields}
                if k in (G,L):
                    v['offer']=x['transfer'];v['credit']=x['releaseRisk']
                    assert np.all(v['offer'][:,9]>=0.)
                    mask=v['offer'][:,9]>1e-10
                    assert np.all(v['offer'][mask,3]==1) and np.max(v['offer'][mask,5])<=.850001
                    if m=='raw' and k==G:
                        assert abs(w['history'][1:]-x['book'][:-1,1:3]/S).max()<1e-12
                        assert abs(v['credit'][:,0]-w['evidence'][:,:,0].sum(1)).max()<1e-11
                        assert abs(v['offer'][:,3]-(w['signals'][:,:2,1].min(1)>0)).max()<1e-8
            nav=v['nav'];assert max(abs(nav-v['cal'][ix]))<1.e-7
            assert np.max(abs(nav[1:]/nav[:-1]-1-v['rows'][:,:3].sum(1)))<1e-9
            a=one(readrows(prev/'05-match/fit.csv'),key=k,cost=c)
            vol=np.std(v['rows'][cut:dev,:3].sum(1),ddof=1)*sqrt(252)
            assert abs(vol-float(a[m+'_vol']))<1e-8
            sums.append(dict(key=k,cost=c,mode=m,vol=vol,scale=1.075 if m=='raw'else float(a['scale']),target=a['goal']))
            blocks[m,k]=v
    labels=sorted({str(u)for v in blocks.values()for u in v['assets']})
    out['symbols']=labels
    for (m,k),v in blocks.items():
        extra=np.array([v['third']*(v['assets'].astype(str)==s)for s in labels]).T
        for t in ['cal','nav','turn','rows','offer','credit']:
            if t in v:out[m+k+t]=v[t]
        out[m+k+'approved']=np.column_stack((v['goal'],extra))
    return out,sums
def run():
    if sealed(data):return
    assert sealed(plan)
    for x in read_json(plan/'protocol.json')['parameters']['detail']['inputs']:assert bind(R/x['file'])==x
    seal(data,[plan],dict(fields='各对照仅提取净值、日历、分仓收益与换手、批准名义与第三仓标识、额度审批、已确认释放。核验先后顺序、日历与共同收益、母版波动及压力限制。'))
    try:
        sums=[]
        for c in COSTS:
            out,u=collect(c);sums+=u;writez(data,c,**out)
        outcsv(data,'anchors',sums);done(data,n=len(sums),daily=True)
    except Exception:fail(data);raise
if __name__=='__main__':run()