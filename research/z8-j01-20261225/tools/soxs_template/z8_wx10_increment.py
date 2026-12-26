"""WX10: incremental checks versus the matching pre-existing WX08 parent, including real state withdrawals."""
from .z8_wx10_neighbors import *
from .z8_wx06_eval import cal,matched,rate,risk
paired=R/'z8-wx10-increment_20261226'
pairs=[('Y50-110','B50'),('Z50-110','J20-50')]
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
    p.update(strategy_id='Z8.WX10-increment',data_visibility=dict(parent=verified(out),code=digest(Path(__file__))))
    p['parameters'].update(pairs=pairs,jobs=jobs,posthoc='事后追问Y、Z的新增部分是否独立于两个上代方案。对照为各自WX08父路径。按同一13段对主压最大和前三正贡献段交叉切回对应上代，逐日库存重放。另按原X/Y/Z各层分解名义、风险与阶段差异。不是新的样本外选择。')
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
