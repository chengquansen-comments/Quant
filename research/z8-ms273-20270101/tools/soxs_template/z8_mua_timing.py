"""Post hoc. Reproduce the submission path at the two previously identified stress dates."""
from .z8_mua_fit import *
timing=home/'14-timing'
def run():
    if sealed(timing):return
    assert sealed(stress)and sealed(metrics)
    freeze(timing,[stress,metrics],dict(keys=[B,D,'211U',selected()],scope='观察到常规及延迟越线后，分别核对原倍率四条路径。MS211U额外重放相同的延迟版本，对齐原压力数组。其余三条复用原模拟。决策日标注的是接下来整个执行区间起点。只作诊断，不能用于选型。'))
    try:
        out=[]
        for c in costs:
            u,mm=sim(c,'211U',sc='single')
            _,p,_=j.checks.stress(u,mm)
            prior0=load(fp(home/'10-delay',c,'211U'))
            np.testing.assert_allclose(p,prior0['pressure'],atol=1.e-11,rtol=0.)
            for v in ['nav','core','goal','order']:np.testing.assert_allclose(u[v],prior0[v],rtol=1.e-11,atol=1.e-9)
            z.store(fp(timing,c,'211U'),pressure=p,**{k:mm[k]for k in ['peak_buy_first','peak_pending','peak_equity','peak_tie_first']})
            for sc,dt in [('normal','2023-10-31'),('single','2023-11-10')]:
                point=dates.index(dt)-cut
                for k in [B,D,'211U',selected()]:
                    if sc=='normal':x,m=path(c,k),path(c,k,True)
                    elif k==B:x,m=j.compare(c,'single')
                    elif k=='211U':x,m=u,mm
                    else:x,m=(load(fp(stress,c,k,'single-raw'+q))for q in ('','-mm'))
                    _,pr,_=j.checks.stress(x,m)
                    for i in range(point-4,point+1):
                        target=x['goal'][i];core0=x['core'][i];held=x['approval'][i,31:35]
                        out.append(dict(cost=c,key=k,case=sc,day=dates[i+cut],nextDay=dates[i+cut+1],anchor=dt,startCrypto=sum(abs(held)),cryptoTarget=sum(abs(target[:4])),semiTarget=sum(abs(target[4:])),endCrypto=sum(abs(core0[:4])),owed=x['decision'][i,22],price=x['limits'][i,4],peak=pr[i],equity=m['peak_equity'][i],pending=m['peak_pending'][i],allBuy=m['peak_buy_first'][i],sameMinute=m['peak_tie_first'][i],btc=target[0],eth=target[1],sol=target[2],hype=target[3]))
        csvout(timing,'review',out);end(timing,diagnostic=True)
    except Exception:fail(timing);raise
if __name__=='__main__':run()