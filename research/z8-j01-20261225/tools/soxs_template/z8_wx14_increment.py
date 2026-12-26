"""WX14: incremental checks versus the matching controls, including real state withdrawals."""
from .z8_wx14_check import *
from .z8_wx06_eval import cal,matched,rate,risk
paired=R/'z8-wx14-increment_20261226'
pairs=[('J04','U04'),('C04','L04'),('D04','C04'),('D04','J04'),('E07','X50-110'),('F21','X50-110'),('F21','T95'),('V21','F21'),('V21','X50-110')]
def run():
    paired.mkdir(exist_ok=True)
    ds=read_json(du.signal.sleeves/'ledger.json')['main']['dates']
    D=np.array([(date.fromisoformat(d)-date.fromisoformat(ds[0])).days for d in ds])
    jobs=[];summary=[];evt=[]
    for k,b in pairs:
        masks=set()
        for c in cost:
            v,r=[np.load(path(j,c))['nav']for j in [k,b]]
            log=np.log(v/r)
            gains={i:float(log[t]-log[l])for i,(l,t) in enumerate(regions)}
            pos=sorted([i for i,x in gains.items()if x>1.e-10],key=lambda i:-gains[i])
            if pos:masks.update([(pos[0],),tuple(sorted(pos[:3]))])
            stats=gate.concentration(gains)
            for i,x in gains.items():evt.append(dict(cost=c,key=k,ref=b,i=i,start=ds[regions[i][0]],end=ds[regions[i][1]],log_gain=x))
            w={str(n)+a:gate.windows(ds,v,r,n,a=='tail')['wins']for n in [126,252]for a in ['head','tail']}
            summary.append(dict(cost=c,key=k,ref=b,relative=v[-1]/r[-1]-1,dcal=cal(v,ds)-cal(r,ds),**stats,**w))
        for mask in sorted(masks):
            sc={}
            for m in mask:
                i,j=regions[m];sc[i]=b;sc[j]=k
            jobs.extend((c,k,b,mask,sc)for c in cost)
    p=read_json(out/'protocol.json')
    p.update(strategy_id='Z8.WX14-increment',data_visibility=dict(parent=verified(out),code=digest(Path(__file__))))
    p['parameters'].update(pairs=pairs,jobs=jobs,posthoc='事后分解。拆分同日与边际风险相加、快慢相关、下行相关、只限新增及存量动态调整。按13段撤销主压最大与前三正贡献，重放全路径。不是新的样本外选择。')
    freeze(paired,p)
    outrows=[];nav=[];cal0=[]
    base.boot(base.prepare())
    for c,k,b,mask,sc in jobs:
        y=execute(c,k,sch=sc);r=np.load(path(b,c))['nav']
        outrows.append(dict(cost=c,key=k,ref=b,mask='+'.join(map(str,mask)),n=len(mask),rel=y.nav[-1]/r[-1]-1,dcal=cal(y.nav,ds)-cal(r,ds)))
        nav.append(y.nav);cal0.append(y.calendar)
    rowsave(paired,'summary.csv',summary);rowsave(paired,'events.csv',evt);rowsave(paired,'omit.csv',outrows)
    store(paired/'paths.npz',nav=np.stack(nav),cal=np.stack(cal0))
    finish(paired,dict(paths=len(jobs),forward=0));print(verified(paired))
if __name__=='__main__':run()
