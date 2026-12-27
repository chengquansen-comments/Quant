"""SV04: decompose frozen V7 and collect support before SV05. No trading."""
from pathlib import Path
import sys, json, io, csv, hashlib, math
from collections import Counter
import numpy as np
H=Path(__file__).resolve().parent
PRE=H.with_name('z8-sv01-20261227')
sys.path[:0]=[str(Path.cwd()),str(PRE)]
sys.setrecursionlimit(5000)
from tools.soxs_template import z6_native_modules as mod, z2_robustness as gate
from tools.market.jm8_v11 import write_frozen
from tools.data_center.storage import atomic_write
from calculate import encode,digest,load
eng=mod.eng
R=mod.root.parent
out=R/'z8-sv04_20261227'
market=R/'z8-sv02_20261227'
costs=('main','stress')
V=eng.VERSION
main_day='2021-10-06'
first='2019-09-03'
def hashes(d):
    rec=load(d/'results.json')
    assert digest(d/'protocol.json')==rec['protocol_sha256']
    for n,h in rec['artifacts_sha256'].items():assert digest(d/n)==h,n
    return digest(d/'results.json')
def freeze(folder,p):
    folder.mkdir(exist_ok=True)
    f=folder/'protocol.json'
    if f.exists():assert load(f)==json.loads(json.dumps(p))
    else:write_frozen(f,p)
def finish(d,summary):
    p=load(d/'protocol.json')
    rec=dict(strategy_id=p['strategy_id'],strategy_version=p['strategy_version'],protocol_sha256=digest(d/'protocol.json'),
      artifacts_sha256={f.name:digest(f)for f in d.iterdir() if f.suffix in ['.csv','.npz']},results=summary)
    write_frozen(d/'results.json',rec)
    print(d.name,hashes(d),flush=True)
def save(d,name,x):atomic_write(d/(name+'.csv'),encode(x))
def npstore(d,name,**arrays):
    b=io.BytesIO();np.savez_compressed(b,**arrays);atomic_write(d/(name+'.npz'),b.getvalue())
def verify_base():
    old=load(mod.out/'protocol.json')['data_visibility']
    assert digest(mod.cache/'receipt.json')==old['cache']
    assert hashes(mod.root)==old['machine']
    assert digest(Path(mod.__file__))==old['code']
    for n,h in load(mod.cache/'receipt.json').items():assert digest(mod.cache/n)==h
    return dict(machine=old['machine'],cache=old['cache'],code=old['code'],signals=hashes(market),
        engine=digest(Path(eng.__file__)),research=digest(Path(__file__)))
def source():
    with np.load(market/'exact.npz')as z:return z['ds'][-len(z['prices']):].tolist(),z['prices']
def indicators(n):
    ds,px=source()
    r=np.diff(px.mean(1),prepend=px[0].mean())
    win=np.lib.stride_tricks.sliding_window_view(r,n)
    sigma=np.r_[np.zeros(n-1),np.sqrt((win*win).mean(1))]
    up=np.r_[np.zeros(n-1),np.sqrt((win.clip(0)**2).mean(1))]
    down=np.r_[np.zeros(n-1),np.sqrt((win.clip(max=0)**2).mean(1))]
    ma=np.lib.stride_tricks.sliding_window_view(np.exp(px),n,axis=0).mean(2)
    strong=np.r_[np.zeros(n-1,bool),(np.exp(px[n-1:])>ma).all(1)]
    weak=np.r_[np.zeros(n-1,bool),(np.exp(px[n-1:])<=ma).all(1)]
    return {d:(sigma[i],bool(strong[i]),bool(weak[i]),up[i],down[i],r[i])for i,d in enumerate(ds)if i>=n}
def eligible(o,q,asset,residual,previous,targets,bundle):
    before=bundle['previous'].get(previous)
    return (bool(o) and bool(q) and asset in ('SOXL','SOXS') and not residual and asset==o[0] and not o[3]
        and before in targets and targets[before][:3]==targets[previous][:3] and abs(o[1])<abs(q))
def support_order(c,bundle):
    seen=[];vol=indicators(21)
    def make(bundle):
        orig=eng.planned_retry(bundle)
        def call(day,previous,cash,quantity,asset,last,targets,market,execution,fee,residual):
            o=orig(day,previous,cash,quantity,asset,last,targets,market,execution,fee,residual)
            if previous in vol and eligible(o,quantity,asset,residual,previous,targets,bundle):
                s,strong,weak,u,v,r=vol[previous]
                seen.append(dict(cost=c,signal=previous,day=day,asset=asset,
                    action='add' if o[1]*quantity>0 else 'trim',strong=int(strong),weak=int(weak),u=u,d=v,r=r,
                    norm=abs(o[1]/quantity)/max(3*s,1e-12),delta=abs(o[1]/quantity)))
            return o
        return call
    fn=eng.frequency.with_globals(eng.replay,planned_retry=make)
    result,_,_=fn(bundle,eng.scenario_inputs(bundle,c))
    b,_,orders,_=mod.reference(c)
    assert mod.clean(result[0]['ledger'])==b
    canonical=lambda z:sorted(json.dumps(y,sort_keys=True)for y in z)
    assert canonical(result[3])==canonical(orders)
    return b,seen
def flat_cost(r,pay):
    lo=0.;hi=1.
    target=np.log1p(r).sum()
    for _ in range(70):
        v=(lo+hi)/2
        if np.min(1+r+pay-v)>0 and np.log1p(r+pay-v).sum()>=target:lo=v
        else:hi=v
    return lo
def measure(dates,b,net):
    ds=np.array(dates)
    output=[];tails=[]
    for name,l in [('all',0),('pre',0),('post',982)]:
        h=982 if name=='pre'else len(ds)
        r=net[l:h];a=b[l:h];j=np.argsort(r)[:math.ceil(.05*len(r))]
        tails.append(dict(window=name,n=len(r),worst=len(j),loss=-r[j].mean(),before=-a[j].mean(),after=(a[j]-r[j]).mean(),
            before_positive=sum(a[j]>0),days_below10=sum(r<-.10),worst_day=dates[l+int(np.argmin(r))],
            worst_return=r.min(),worst_before=a[r.argmin()],worst_after=r.min()-a[r.argmin()]))
        for clock,x in [('before',a),('whole',r),('after',r-a)]:
            for threshold in (.03,.05,.075,.10):
                p=(-x-threshold).clip(0)
                idx=np.argsort(-p)
                def cap(n):
                    k=p.copy();k[idx[:n]]=0.
                    return flat_cost(r,k)*1e4
                output.append(dict(window=name,clock=clock,threshold=threshold,n=len(r),hits=sum(p>0),
                    dates=','.join(ds[l+idx[:3][p[idx[:3]]>0]]),max_share=p.max()/sum(p)if sum(p)else None,
                    max3=sum(p[idx[:3]])/sum(p) if sum(p) else None,break_even_bp=cap(0),omit1_bp=cap(1),omit3_bp=cap(3)))
    return output,tails
def run():
    meta=verify_base()
    p=dict(strategy_id='Z8.SV04',strategy_version='0.1.0',controls=[V],baseline=V,capital=1,costs=costs,
       windows=['2017-01-03',first,main_day,'2025-09-05','2026-12-10'],data_visibility=meta,
       parameters=dict(thresholds=[.03,.05,.075,.10],primary=.05,
         support='已看历史，主成本开盘前跌超1/2/3/5/7.5/10点共274/163/102/38/11/5期，后两档稀疏。不用事后赔付挑选阈值。'),
       execution='原V7低频版日线、原成交和收盘。开盘前含已发生的盘前成交、费用、融资，开盘后含外层调资与日内市场变化。假设给付按每期期初权益折算，仅事后估计。',
       scoring='只做历史机制诊断。最差5%日收益按先后段分拆，按整期、开盘前、开盘后分别计算超损赔付复利打平数、撤前一及前三。无期权链、无合约交易与前瞻。另核原长腿同档维护的样本数。')
    freeze(out,p);print('frozen',digest(out/'protocol.json'),flush=True)
    bundle=mod.bundle_cache();bars=[];seen=[];allp=[];allt=[]
    for c in costs:
        book,details=support_order(c,bundle)
        start=next(i for i,t in enumerate(book)if t['date']==main_day)
        b=book[start:];v=np.array([q['nav']for q in b])
        before=np.array([q['before_open']for q in b[1:]])/v[:-1]-1
        r=np.diff(v)/v[:-1];ds=[q['date'] for q in b[1:]]
        assert len(ds)==1300 and ds[981]=='2025-09-05'
        bars.extend(dict(cost=c,signal=b[i]['date'],day=d,before=before[i],after=r[i]-before[i],net=r[i])for i,d in enumerate(ds))
        payoff,tails=measure(ds,before,r)
        allp.extend(dict(cost=c,**q)for q in payoff);allt.extend(dict(cost=c,**q)for q in tails)
        seen.extend(details)
    for name,data in [('daily',bars),('maintenance',seen),('payoff',allp),('tail',allt)]:save(out,name,data)
    finish(out,dict(paths=2,new_rules=0,forward=0,orders=False))
if __name__=='__main__':run()

