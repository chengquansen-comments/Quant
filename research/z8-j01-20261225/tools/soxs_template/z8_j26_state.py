"""Matched account and prior inventory test: switch only the SOL policy at one common decision."""
from .z8_j27_events_r2 import *
match26=root.with_name('z8-j26-state_20261225')
def run():
    match26.mkdir(exist_ok=True)
    p=read_json(basket/'protocol.json')
    ids={f'Z8.J26-{v}-{a[3:6]}-to-{u[3:6]}@0.1.0':(v,a,u)for v in ['two','three']for a,u in [(j1,j25),(j25,j1)]}
    p.update(strategy_id='Z8.J26-state',variants=ids,data_visibility=dict(source=verified(basket),base=verified(root),code=digest(Path(__file__))),
     scoring='在入篮日两条连续权益已不同。事后补充一对同资本、同前序库存的交叉对照。在指定起始路径的09-05决策才接管，继承原状态及截至该日的日级风险信号，不重开账。每种篮子和成本各两种起点。采用相同J25风险尺度序列。按两种顺序平均做对数差分解。仅诊断，不选优。')
    freeze(match26,p);boot(checks24.cached())
    out=[];states=[];rr=[]
    for v,fold in [('three',root),('two',basket)]:
        idx,z=load(fold)
        if v=='two':
            for c in cost:
                with np.load(basket/(c+'_two.npz'))as u:
                    set_two(c,u);du.control[c][j25]=u['cut']
        for c in cost:
            alt=[]
            for a,u in [(j1,j25),(j25,j1)]:
                y=engine(c,a,schedule={split:u})
                i=idx[a,c,'normal'];ds=du.dates;ix=du.ctx[c,'funded'].ix
                np.testing.assert_array_equal(y.nav[:split+1],z['nav'][i,:split+1])
                np.testing.assert_array_equal(y.calendar[:ix[split]+1],z['cal'][i,:ix[split]+1])
                prev=y.source['ledger'][ix[split]-1]
                np.testing.assert_allclose(np.array(prev[5][:4])*prev[6][:4]/prev[4],z['held'][i,split-1],atol=1.e-10)
                n=y.nav[split:];cal=y.calendar[ix[split]:]
                base=z['nav'][i,split:];oldcal=z['cal'][i,ix[split]:]
                dd=lambda s:max(1-s/np.maximum.accumulate(s))
                mul=n[-1]/base[-1] if a==j1 else base[-1]/n[-1]
                alt.append(np.log(mul))
                out.append(dict(basket=v,cost=c,history=a,strategy=u,start=n[0],end=n[-1],old_end=base[-1],old_dd=dd(oldcal),dd=dd(cal),j25_over_j01=mul-1,ann=gate.engine.nav_stats(n,ds[split:])['cagr']))
                states.append(y.nav)
            r=lambda k:z['nav'][idx[k,c,'normal'],-1]/z['nav'][idx[k,c,'normal'],split]
            allgap=np.log(r(j25)/r(j1));effect=np.mean(alt);path=allgap-effect
            rr.append(dict(basket=v,cost=c,total=np.expm1(allgap),same_J01=np.expm1(alt[0]),same_J25=np.expm1(alt[1]),mean_policy=np.expm1(effect),inherited=np.expm1(path),log_total=allgap,log_policy=effect,log_inherited=path))
            print(rr[-1],flush=True)
    rowsave(match26,'switch.csv',out);rowsave(match26,'decomp.csv',rr)
    store(match26/'nav.npz',dates=du.dates,nav=np.stack(states))
    finish(match26,dict(paths=len(out),forward=0));print(verified(match26))
if __name__=='__main__':run()
