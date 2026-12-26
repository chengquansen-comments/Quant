"""WX06-T. Use the archived five-minute third-sleeve capacity panels. No credit before settlement."""
from .z8_wx06_water import *
from . import z8_j31_verify as prev
from .z8_wx03_review_r2 import risk
import inspect
def venue(mode,h):
    src=inspect.getsource(nt.exec_fn)
    def replace(a,b):
        nonlocal src
        assert src.count(a)==1
        src=src.replace(a,b)
    replace("qtycap=known[:,:,0]*part","qtycap=known[:,:,0]*part*np.where(changed<0,mult,1.)")
    replace("        confirmed=0.","""        confirmed=0.
        recall=max(0.,qty@start-deploy)
        requested=max(0.,-changed.clip(max=0)@opening)
        obligated=max(money,(np.maximum(target-qty,0.)@opening)*(1.+fee))
        meter=[]""")
    replace("            if b==0:","""            cash=max(0.,traded[sell].sum()*(1.-fee)-obligated-np.maximum(funding,0.).sum())
            meter.append((min(recall,cash),float((qty-pos).clip(min=0)@opening)))
            if b==0:""")
    replace("        lots=np.rint","""        obs={'need':recall,'sell_req':requested,'bins':len(meter),'usd_minutes':sum(max(0.,recall-v[0])*5 for v in meter)}
        for tag,idx in zip(['5','15','30','60','end'],[0,2,5,11,-1]):
            obs['back'+tag],obs['sell'+tag]=meter[idx]
        lots=np.rint""")
    replace("extra=dict(confirmed=confirmed,","extra=dict(**obs,confirmed=confirmed,")
    env=dict(vars(nt),mult=h)
    exec(src,env)
    return env['exec_fn'](mode)
failed=short
short=R/'z8-wx06-native-r2_20261226'
def run():
    if not (failed/'failed_run.json').exists():base.write_frozen(failed/'failed_run.json',dict(protocol_sha256=digest(failed/'protocol.json'),error='原生固定规模首轮误将复利路径与固定规模J31比较，校验中止。固定与复利两账分别显式传入，假设与门槛不变。'))
    short.mkdir(exist_ok=True)
    p=read_json(out/'protocol.json')
    p.update(strategy_id='Z8.WX06-T-r2',data_visibility=dict(previous=digest(failed/'failed_run.json'),parent=digest(out/'protocol.json'),code=digest(Path(__file__)),lib=digest(Path(nt.__file__)),source=verified(base.extra),tape=verified(du.panel.out)))
    p['parameters']['T']='对齐原生J31固定7.5万，并列7.5万起复利。原生买方参与率正常5%、薄2.5%，卖方在此基础乘1/1.5/2，深度上限不变。净额在每个观察点以当时已卖扣费、全额买方义务及已知正资金费后，不高于净召回需求；仅作资金可确认上限，不接回风险预算。另复算整期虚拟无HYPE。自第982期起算同期。'
    freeze(short,p)
    old=data(base.extra,'two');two=[];paths=[]
    base.boot(base.prepare(two=True))
    for c,k in product(cost,main):
        y=execute(c,k)
        assert not any(t[2]==3 for t in y.source['requests'])
        vals=dict(cost=c,key=k,total=y.nav[-1]/y.nav[982]-1,dd=risk(y.calendar[1430:])['dd'])
        if k=='J01':
            t=next(x for x in old if x['cost']==c and x['key']==j1)
            np.testing.assert_allclose([vals['total'],vals['dd']],[float(t['post_end']),float(t['post_dd'])])
        two.append(vals);paths.append(y.nav)
    rowsave(short,'two.csv',two);store(short/'two.npz',nav=np.stack(paths))
    print('two checked',flush=True)
    prev.prepare_native()
    old=data(base.extra,'native')
    records=[];days=[];nav=[];cals=[]
    for c,k,f,mode,h in product(cost,main,[True,False],['liquid','thin'],[1,1.5,2]):
        fn,fees=venue(mode,h);fees[0]=nt.ctx[c].fee
        arg=(nt.sl,nt.dates,nt.tape,nt.ctx[c],fn,size)
        sim=lambda amt,fix:fixed.locally(custom(amt,fix),wxquote=lambda i,j,limit,opening,tick,first,flat,rotate: shift(limit,opening,tick,50) if k=='C50' or (k=='A50'and first and not flat) or (k=='B50'and not first) or (k=='D50'and rotate) or (k=='E50'and flat) else limit)
        a,t=fixed.locally(fixed.run_engine,simulator=sim)(c,j1,size,native=arg,fixed=f)
        info=dict(key=k,cost=c,ledger='fixed'if f else'compound',mode=mode,factor=h)
        v=a['nav'];cal=a['calendar'];n=len(v)-1
        assert n==94
        dd=risk(cal)['dd'];ret=v[-1]/size-1
        if f and k=='J01' and h==1 and mode=='liquid':
            item=next(z for z in old if z['key']==j1 and z['cost']==c)
            np.testing.assert_allclose([ret,dd],[float(item['total']),float(item['dd'])],rtol=1.e-10)
        fields='need sell_req back5 back15 back30 back60 backend sell5 sell15 sell30 sell60 sellend usd_minutes request matched over paid fee slip'.split()
        stats={name:sum(row[name]for row in t)for name in fields}
        stats.update(recall_days=sum(row['need']>1.e-5 for row in t),sell_days=sum(row['sell_req']>1.e-5 for row in t),miss_days=sum(row['need']-row['backend']>1.e-5 for row in t))
        for row in t:
            assert row['backend']<=row['need']+1.e-7 and row['sellend']<=row['sell_req']+1.e-6
            if row['need']>1.e-6 or row['sell_req']>1.e-6:days.append(dict(**info,day=row['day'],**{n:row[n]for n in fields}))
        records.append(dict(i=len(nav),**info,total=ret,dd=dd,**stats))
        nav.append(v);cals.append(cal)
    rowsave(short,'native.csv',records);rowsave(short,'calls.csv',days)
    store(short/'native.npz',dates=nt.dates,nav=np.stack(nav),cal=np.stack(cals))
    finish(short,dict(paths=len(nav),forward=0))
    print(verified(short))
if __name__=='__main__':run()
