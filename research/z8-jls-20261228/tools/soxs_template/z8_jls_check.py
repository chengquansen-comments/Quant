"""Replay delays and inventories, and scale the heavier side using the actual full engine."""
from .z8_jls_flow import *
map0={k:(S0,S1)[n%2]for n,k in enumerate(items)}|{k:place('flow'+str(n%2))for n,k in enumerate(more)}
mix=items|more
def checkpath(k):return place('check-'+k.lower())
def view(c,k,s='normal'):
    if k in bench:return ledger(c,k,s)
    directory=map0[k] if s=='normal' else checkpath(k)
    return dict(np.load(directory/f'{s}-{c}-{k}.npz'))
def compute(c,k,s='normal',scale=None,off=()):
    if k in bench:return solver(c,k,s,scale)
    return (replay if k in items else newpath)(c,mix[k],s,scale,off)
def check(k,match=True):
    f=checkpath(k)
    try:
        seal2(f,k+'-check',{k:mix[k]},dict(tests=[*tests,'native'],match=match,
           clock='沿袭原始对照的单移、旧仓阻塞、核心减仓半量、第三仓半量、去布油、94期原生起账。匹配用实际平均总名义较高一侧缩减双核申请，1.075起每次按差额修正，至多四次偏差0.1个百分点。匹配分段另用无息现金比例归因。'),[stage0,map0[k],D5,AU,*[checkdir(parent)]])
        boot();rows=[];ma=[]
        for s in tests:
            for c in cost:
                x=compute(c,k,s);rows.append(saveone(f,k,c,s,x))
        if match:
            for c in cost:
                a=view(c,k)
                for ref in bench:
                    b=view(c,ref);side=mean0(a)>mean0(b)
                    high,lo,name=(a,b,k)if side else(b,a,ref)
                    scale=1.075
                    for i in range(4):
                        gap=mean0(high)-mean0(lo)
                        if abs(gap)<=.001:break
                        scale=min(1.075,float(scale*(1-gap/(high['book'][:,6:8].sum(1).mean()/size))))
                        high=compute(c,name,scale=scale)
                    gap=mean0(high)-mean0(lo);x,y=(high,b)if side else(a,high)
                    t=perf(x,y,0,1300);v=perf(y,y,0,1300)
                    ma.append(dict(key=k,cost=c,ref=ref,gap=gap,scaled=name,scale=scale,ok=int(abs(gap)<=.001),relative=t['relative'],cm=t['calmar']-v['calmar'],dd=t['dd']-v['dd'],events=t['n20'],baseEvents=v['n20'],gross=t['gross'],baseGross=v['gross'],cagr=t['cagr'],baseCagr=v['cagr']))
                    store(f/f'match-{c}-{ref}.npz',book=high['book'],nav=high['nav'],cal=high['cal'])
                    print(c,ref,round(gap,5),t['relative'],flush=True)
            rowsave(f,'matches.csv',ma)
        nt.prepare_native()
        for c in cost:rows.append(saveone(f,k,c,'native',compute(c,k,'native')))
        rowsave(f,'index.csv',rows);finish(f,dict(orders=False,forward=0));print(verified(f))
    except Exception as exc:fail(f,exc);raise
if __name__=='__main__':check(sys.argv[1],len(sys.argv)==2)

