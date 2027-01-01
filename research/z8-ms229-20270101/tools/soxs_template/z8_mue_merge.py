"""MS225-228. Reconcile primary stresses and the two diagnostic-only execution reruns."""
from .z8_mue_extension import *
integrated=home/'13-merged'
def run():
    if sealed(integrated):return
    assert sealed(pressC)and sealed(addon)and sealed(metricsC)
    freeze(integrated,[pressC,addon,metricsC],dict(primary=leadersC(),after=extras(),scope='保持原训练选择。事后补足原倍率观察项的执行环境，完整行按模式和日期防止重复。'))
    try:
        table0=[];rows=table(pressC,'scenarios')+table(addon,'scenarios')
        for k in subjects:
            origin='control'if k in anchors else 'locked'if k in leadersC()else 'diagnostic'if k in extras()else 'partial'
            env=scenes if origin!='partial'else scenes[:2]
            for c in costs:
                for mode in modes:
                    perf=pick(rows,key=k,mode=mode,cost=c,phase='actual')
                    assert len(perf)==len(env)and {q['case']for q in perf}==set(env)
                    data=[load(fp(addon if k in extras()and sc not in scenes[:2]else pressC,c,k,sc+'-'+mode))for sc in env]
                    for key in ('pressure','heavy'):
                        mat=np.stack([v[key]for v in data])
                        for ph in ['actual','dual','post','late','native94']:
                            l,r=phases[ph];t=mat[:,l-cut:r-cut];h=t.max(0)
                            i,day=np.unravel_index(t.argmax(),t.shape)
                            table0.append(dict(key=k,cost=c,mode=mode,type=key,role=origin,phase=ph,n=len(env),peak=max(h),alerts=sum(h>=1.),over=sum(h>2.),date=dates[l+day],case=env[i],dates='|'.join(dates[l+n]for n in np.flatnonzero(h>=1.))))
        csvout(integrated,'union',table0);csvout(integrated,'scenarios',rows)
        comparisons=[]
        m=table(metricsC,'metrics')
        for a0,b0 in sorted(set([('225TG',T),('225GT',G),('225GT','225TG'),('226N',G),('226W',G),('226W','226N'),('227P',G),('227F',G),('228L','225TG'),('228S','228L'),('228L',leadersC()[0]),('228S',leadersC()[0])])):
            for mode in modes:
                for c in costs:
                    for ph in ('actual','dual','post','late','native94'):
                        pick0=lambda k:one(m,key=k,phase=ph,ref=B,cost=c,mode=mode)
                        high,low=pick0(a0),pick0(b0)
                        delta=lambda key:float(high[key])-float(low[key])
                        comparisons.append(dict(key=a0,ref=b0,cost=c,mode=mode,phase=ph,dYear=delta('cagr'),dDD=delta('dd'),dCM=delta('calmar'),relative=float(high['multiple'])/float(low['multiple'])-1.,turn=delta('turn'),preserved=delta('dd')<=.001 and delta('cagr')>=-.005 and float(high['calmar'])/float(low['calmar'])>=.995))
        csvout(integrated,'pairs',comparisons);end(integrated,after=extras())
    except Exception:fail(integrated);raise
if __name__=='__main__':run()