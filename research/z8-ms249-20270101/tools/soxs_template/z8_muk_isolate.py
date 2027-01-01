"""Post-screen diagnostics. Do not substitute a different candidate after viewing holdout data."""
from .z8_muk_fit import *
isolate=home/'19-isolate'
focus='251B'
def task(job):
    c,tag,top=job
    original=model.offer
    needle='add=min(room0,(previous+pace*amp)/gross)'
    body=inspect.getsource(original);env=dict(original.__globals__,fixedAmount=top)
    assert body.count(needle)==1
    exec(compile(body.replace(needle,'add=min(room0,(previous+pace*amp)/gross,fixedAmount/gross)'),'<fixed allowance>','exec'),env)
    def diagnostic(key,grant,trend,room,credit,prev,amp,args):
        if tag=='parkOnly':return original(key,grant,trend,room,0.,prev,amp,args)
        # Ordinary enhancement under the same total risk line and caps, no credit for assumed receipts.
        return env['offer'](key,grant,trend,room,1.,prev,amp,args)
    with patch.object(model,'offer',diagnostic):
        x,_=sim(c,focus,minute=False)
    assert np.max(x['transfer'][:,9])<=top+1.e-9
    if tag=='parkOnly':assert not x['transfer'][:,9].any()
    z.store(fp(isolate,c,tag),**{n:x[n]for n in ('nav','cal','rows','goal','turn','transfer','priority')})
    print(c,tag,flush=True)
def run():
    if sealed(isolate):return
    assert sealed(metricsC)and leadersC()[0]==focus
    caps={}
    for c in costs:
        a0=raw(c,focus)['transfer'][:train-cut]
        active=(a0[:,0]>1.e-9)&(a0[:,3]>0)&(a0[:,4]<.85)&(a0[:,12]>a0[:,1]+1.e-9)
        caps[c]=float(a0[:,9].sum()/active.sum())
    freeze(isolate,[metricsC,fitC],dict(caps=caps,controls={t:'Z8.MS252-diag-'+t+'@0.1.0'for t in ['parkOnly','fixedTrend']},scope='观察原倍率后提出的反证。保留MS251B第三仓规则。parkOnly关闭转移。fixedTrend不用加密减仓择时，按开发段符合半导体双强、原总压力有余及倍率有空间日期的平均额外申请固定名义上限，保留原节奏和风险线。分列实现偏差，不以其替代等风险。仅作归因，不参与选型。'))
    try:
        with ProcessPoolExecutor(int(os.getenv('MUK_N','2')))as pool:
            list(pool.map(task,[(c,tag,caps[c])for tag in ('parkOnly','fixedTrend')for c in costs]))
        rr=[]
        for c in costs:
            for key in ('parkOnly','fixedTrend',focus):
                x=raw(c,focus) if key==focus else load(fp(isolate,c,key))
                for ref in (G,B,focus):
                    y=raw(c,ref)
                    for ph in ('actual','dual','post','earlyClean','late','native94'):
                        l,r=phases[ph];s=slice(l-cut,r-cut)
                        obs=(x['rows'][l:r,:3]-y['rows'][l:r,:3]).sum(0)*S
                        rr.append(dict(key=key,cost=c,ref=ref,phase=ph,extra=x['transfer'][s,9].mean(),sector=abs(x['goal'][s,4:]).sum(1).mean(),park=x['rows'][l:r,6].mean(),cashCrypto=obs[0],cashSemi=obs[1],cashPark=obs[2],**a.metric(x,y,l,r)))
        csvout(isolate,'compare',rr);end(isolate,diagnostic=True)
    except Exception:fail(isolate);raise
if __name__=='__main__':run()