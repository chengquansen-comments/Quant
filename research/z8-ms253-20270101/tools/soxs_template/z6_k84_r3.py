"""Z6.84. Frozen V7 economic exposure, reset accounting and Z6.45 replication."""
from . import z6_ahk45 as ref
from .z6_ahk45 import f,gate,read_json,digest,Path,fees,cost,save,read,cut,np,gzip,json,date
from tools.data_center.storage import atomic_write
from tools.market import jm8_v11 as writer
from collections import Counter,defaultdict
from itertools import product
import math,io
from functools import lru_cache
failed=f.ROOT/'z6-k84_20261220'
failed2=f.ROOT/'z6-k84-r1_20261220'
failed3=f.ROOT/'z6-k84-r2_20261220'
folder=f.ROOT/'z6-k84-r3_20261220'
ind=f.ROOT/'z6-independent_20261220'
kold=f.ROOT/'z6-k-hold-r2_20261220'
v7=ref.eng.VERSION
direct=ref.labels[-1]
def verify(p):
    u=read_json(p/'results.json')
    for n,h in dict(u['artifacts_sha256'],**{'protocol.json':u['protocol_sha256']}).items():assert digest(p/n)==h,(p,n)
    return digest(p/'results.json')
def yrs(ds):return (date.fromisoformat(ds[-1])-date.fromisoformat(ds[0])).days/365.25
def store(destination,**a):
    b=io.BytesIO();np.savez_compressed(b,**a);atomic_write(destination,b.getvalue())
def finish(p,results,code=None):
    a=read_json(p/'protocol.json')
    rec=dict(strategy_id=a['strategy_id'],strategy_version=a['strategy_version'],protocol_sha256=digest(p/'protocol.json'),artifacts_sha256={v.name:digest(v) for v in p.iterdir() if v.suffix in ['.csv','.json','.npz'] and v.name not in ('results.json','protocol.json','state.json')},results=results,audit_code=code)
    if not (p/'results.json').exists():writer.write_frozen(p/'results.json',rec)
    else:assert read_json(p/'results.json')==json.loads(json.dumps(rec))
def freeze(p,proto):
    if not (p/'protocol.json').exists():writer.write_frozen(p/'protocol.json',proto)
    else:assert read_json(p/'protocol.json')==json.loads(json.dumps(proto))
def calc(c):
    ds,v,refw,flow,plans=ref.init(c);p,o,meta=ref.quotes(ds);w=plans[direct]
    z=json.load(gzip.open(ind/(c+'.json.gz')))
    shadow=z['rows'];assert [q['day'] for q in shadow]==ds
    native=read_json(kold/(c+'_V7.json'))
    np.testing.assert_array_equal(v,native['nav'])
    turns=np.array(native['turn'])
    raw=read(ref.root/(c+'_daily.csv'))
    soxs,soxl,spy=np.array([r['signed'] for r in shadow]).T
    us=-3*soxs;ul=3*soxl
    assert min(min(us),min(ul))>=-1e-10
    np.testing.assert_allclose(refw[:,0],(us+ul)/v,rtol=1.e-10,atol=1.e-12)
    np.testing.assert_allclose(refw[:,1],spy/v,atol=1.e-10)
    k=np.divide(4*us-2*ul,us+ul,out=np.zeros_like(us),where=(us+ul)>0)
    gear=np.array([a['gear'] for a in shadow]);orders=defaultdict(list)
    for r in read(ref.root/(c+'_intents.csv')):orders[r['day']].append(r['reason'])
    # Only close-known intents and next regime may set trading flags. Settled fills are accounting data.
    flags=[]
    for i,d in enumerate(ds):
        prev=max(0,i-1);labels=orders.get(d,[])
        reasons=set(q.replace('CARRY_','') for q in labels)
        risk=bool(reasons&{'WEATHER_COVER','RISK_CUT','DAILY_SHOCK_PROTECTION','MACRO_COVER'}) or gear[i]==.75 and gear[prev]!=.75
        route='SWITCH_EXIT' in reasons or (w[i,1]>1e-10)!=(w[prev,1]>1e-10)
        event=bool(labels) or gear[i]!=gear[prev] or route
        flags.append((int(bool(labels)),int(risk),int(route),int(event)))
    flags=np.array(flags);a0=ds.index(cut)
    trace=[];groups=[];report=[];ys=np.load(ref.out/'paths.npz')
    for window,start in [('all',0),('test',a0)]:
        d=ds[start:];x,s,info=ref.run(d,p[start:],o[start:],w[start:],fees[c])
        np.testing.assert_array_equal(x,ys[c+window+direct])
        np.testing.assert_array_equal(v[start:]/v[start],ys[c+window+'V7'])
        assert len(s)==len(d)-1
        orig=read(ref.out/(c+'_'+window+'_reconcile.csv'))
        np.testing.assert_allclose(s[:,4:6],np.array([[u['SOXX_qty'],u['SPY_qty']] for u in orig],float),rtol=1e-12)
        total=defaultdict(float);tmp=defaultdict(list)
        for m,day in enumerate(d[:-1]):
            i=m+start;old=max(0,i-1);r=p[i,0]/p[old,0]-1
            chip,sp=refw[i];vw=v[i+1]/v[i]-1;rv=math.log1p(vw);dv=x[m+1]/x[m]-1
            nxt=p[i+1]/p[i]-1;naive=chip*nxt[0]+sp*nxt[1]
            transfer=fills=basis=reset=reprice=denom=proposal=new=0.
            if m:
                h=raw[i];prior=refw[old,0]
                factor=v[old]/v[i]
                assert abs(float(h['soxx_pnl'])/v[i]-prior*r*factor)<1e-10
                reset=-k[old]*prior*r*factor
                basis=(float(h['basis'])+float(h['reset']))/v[i]-reset
                transfer=float(h['transfer'])/v[i];fills=float(h['fills'])/v[i]
                correction=(w[old,0]-prior)*(1+r)*x[m-1]/x[m]
                reprice=transfer+fills-correction
                denom=prior*(1+r)*(factor-x[m-1]/x[m])
                new=w[i,0]-chip
            delta=s[m,18]/x[m]*p[i,0]/o[i+1,0]
            assert abs(reset+basis+reprice+denom+new-delta)<1.e-8,(i,delta)
            a=o[i+1,0]/p[i,0]
            amount=abs(s[m,18])/x[m];other=abs(s[m,19])/x[m]
            zsign=np.sign(delta)*a
            price_r=rv/vw if vw else 1.
            eqlog=math.log1p(dv)/dv if dv else 1.
            record=dict(cost=c,window=window,day=day,execution=ds[i+1],k=k[i],gear=gear[i],chip=chip,spy=sp,has_order=flags[i,0],risk=flags[i,1],anchor=flags[i,3],
                v7_log=rv,v7_soxx=price_r*chip*nxt[0],v7_spy=price_r*sp*nxt[1],v7_residual=price_r*(vw-naive),
                direct_log=math.log1p(dv),soxx_log=(s[m,10]+s[m,12])*eqlog/x[m],spy_log=(s[m,11]+s[m,13])*eqlog/x[m],cost_log=-s[m,14]*eqlog/x[m],interest_log=-s[m,15]*eqlog/x[m],
                turn=amount+other,chip_turn=amount,spy_turn=other,reset_signed=zsign*reset,basis_signed=zsign*basis,prior_signed=zsign*reprice,nav_signed=zsign*denom,proposal_signed=zsign*new,
                reset_absolute=a*abs(reset),no_reset_local=a*abs(delta-reset)+other,prior_transfer=transfer,prior_fills=fills,active_order=new)
            assert abs(record['direct_log']-sum(record[key] for key in ['soxx_log','spy_log','cost_log','interest_log']))<1.e-10
            trace.append(record)
            for key in ('all','empty' if chip<=1.e-12 else 'negative' if k[i]<0 else 'inverse' if k[i]>4-1e-8 else 'mixed','order' if flags[i,0] else 'idle','risk' if flags[i,1] else 'normal'):
                tmp[key].append(record)
        for key,vv in tmp.items():
            sums={q:sum(r[q] for r in vv) for q in list(vv[0])[11:]}
            sums.update({q:sums[q]/yrs(d) for q in ['turn','chip_turn','spy_turn','reset_signed','prior_signed','nav_signed','proposal_signed','basis_signed','reset_absolute','no_reset_local']})
            groups.append(dict(cost=c,window=window,bucket=key,n=len(vv),mean_exposure=np.mean([r['chip'] for r in vv]),**sums))
        assert abs(groups[-len(tmp)]['turn']-info['turn'])<1.e-8
        report.append(dict(cost=c,window=window,version=direct,**info))
    store(folder/(c+'.npz'),days=ds,p=p,op=o,target=w,ref=refw,flow=flow,k=k,gear=gear,flags=flags,v7=v,turns=turns)
    return trace,groups,report
def main():
    if (failed/'protocol.json').exists() and not (failed/'failed_run.json').exists():writer.write_frozen(failed/'failed_run.json',dict(protocol_sha256=digest(failed/'protocol.json'),reason='早段159个无芯片仓交易日K无定义，r1单独分组，重置项记零。'))
    if (failed2/'protocol.json').exists() and not (failed2/'failed_run.json').exists():writer.write_frozen(failed2/'failed_run.json',dict(protocol_sha256=digest(failed2/'protocol.json'),reason='零仓浮点舍入导致仅相对容差断言失败，r2增加1e-12绝对误差容限。'))
    if (failed3/'protocol.json').exists() and not (failed3/'failed_run.json').exists():writer.write_frozen(failed3/'failed_run.json',dict(protocol_sha256=digest(failed3/'protocol.json'),reason='归档函数参数与价格字段p重名，r3修正。'))
    folder.mkdir(exist_ok=True)
    with f.catalog_lock(folder):
        hashes={p.name:verify(p) for p in [ref.root,ref.out,ind,kold]}
        proto=dict(strategy_id='Z6.84',strategy_version='0.1.0',baseline=v7,controls=[direct],variants=['Z6.84-ledger@0.1.0'],capital=1,costs=fees,windows=['2017-01-03',cut,'2026-12-10'],execution='V7原状态及实际模拟成交，SOXX与SPY复权收盘定量、次开全成；原两档成本，独立复利。',parameters=dict(events=read_json(ref.out/'protocol.json')['parameters']['events'],definition='K=(4×空SOXS底层名义−2×多SOXL底层名义)/合计。K只用收盘既有头寸，无芯片仓时记零、另列空仓组。SOXX主动目标为P100-G100。'),scoring='逐日对账，前收K分组对数收益；SOXX净订单精确拆成前日持有的K重置、基差、前案落地及调拨、净值差、新指令与档位。乘净单方向和次开/前收，拆成换手；另报只删除K项的单步效果，不视为递推回测。',data_visibility=dict(inputs=hashes,code=digest(Path(__file__)),adapter=digest(Path(ref.__file__))))
        freeze(folder,proto)
        trace=[];group=[];results=[]
        for c in cost:
            t,g,v=calc(c);trace+=t;group+=g;results+=v
        save(folder,'daily.csv',trace);save(folder,'groups.csv',group)
        finish(folder,dict(reproduction=results,summary=group))
        print('verified',results)
if __name__=='__main__':main()
