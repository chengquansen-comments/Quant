"""Match both parents and retest execution on fixed rule sets."""
from .z8_jlr_exposure_r1 import *
from . import z8_jpl_audit as baseaudit
family=all0|second|thirdset|recs|stricts
stamps=[(FIRST,grids[0]),(SECOND,grids[1]),(G1,partitions[0]),(G2,partitions[1]),(M1,dict(list(thirdset.items())[::2])),(M2,dict(list(thirdset.items())[1::2])),(K1,recs),(K2,stricts)]
def site(k):return next(f for f,m in stamps if k in m)
def loadr(k,c,s='normal'):
    if k in refs:return baseaudit.at(k,c,s)
    file=site(k)/f'{c}-{k}.npz' if s=='normal'else outp('check-'+k.lower())/f'{s}-{c}.npz'
    return dict(np.load(file))
def calc(c,k,s='normal',scale=None):
    if k==base:return sim5(c,k,s,scale=scale)
    if k==anchor:return layer(c,plans[anchor],s,scale=scale)
    if k in all0:return route(c,family[k],s,scale)
    if k in second:return joint(c,family[k],s,scale)
    if k in thirdset:return route3(c,family[k],s,scale)
    return simulate4(c,family[k],s,scale,k in recs)
def run(k):
    f=outp('check-'+k.lower())
    freeze0(f,'check-'+k,{k:family[k]},dict(basis={c:digest(site(k)/f'{c}-{k}.npz')for c in cost},selection='对接近目标、具有反证价值或暴露缺口的代表方案，按两基线各自重算同敞口，取实际平均总名义较高侧按偏差缩减核心输入，最多修正四次，误差0.10点。额外延迟一个共同决策、阻塞、加密减仓半量、第三仓半量、去布油和94期原生。'),[M1,M2])
    boot();mx=[]
    for c in cost:
        a=loadr(k,c)
        for ref in refs:
            b=loadr(ref,c);side=mean0(a)>mean0(b)
            high,lo,name=(a,b,k)if side else(b,a,ref)
            scale=1.075
            for i in range(4):
                gap=mean0(high)-mean0(lo)
                if abs(gap)<=.001:break
                scale=min(1.075,float(scale*(1-gap/(high['book'][:,6:8].sum(1).mean()/size))))
                high=calc(c,name,scale=scale)
            gap=mean0(high)-mean0(lo);x,y=(high,b)if side else(a,high)
            t=funds.core.stats(x,y,0,1300);v=funds.core.stats(y,y,0,1300)
            mx.append(dict(key=k,cost=c,ref=ref,gap=gap,scaled=name,scale=scale,ok=int(abs(gap)<=.001),relative=t['relative'],cm=t['calmar']-v['calmar'],dd=t['dd']-v['dd']))
            store(f/f'match-{c}-{ref}.npz',book=high['book'],nav=high['nav'],cal=high['cal'])
            print(c,ref,round(gap,5),t['relative'],flush=True)
    for s in [*tests,'native']:
        if s=='native':nt.prepare_native()
        for c in cost:
            a=calc(c,k,s);b=loadr(anchor,c,s)
            store(f/f'{s}-{c}.npz',**a)
            print(k,s,c,round(a['nav'][-1]/b['nav'][-1]-1,4),sum(a['limits'][:,4]>=1),flush=True)
    rowsave(f,'matches.csv',mx);finish(f,dict(orders=False,forward=0));print(verified(f))
if __name__=='__main__':run(sys.argv[1])

