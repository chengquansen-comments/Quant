"""Equal exposure actual replay, adverse execution and policy withdrawals."""
from .z8_jld_core import *
batchdirs=[part4(i)for i in range(3)]
def source4(k):return part4(list(proposals).index(k)%3)
def case4(k):return here('test-'+k.lower())
def remove4(k):return here('remove-'+k.lower())
def read4(c,k,s='normal'):
    if k in controls4:return look(c,k,s)
    f=source4(k)if s=='normal'else case4(k)
    return dict(np.load(f/f'{s}-{c}-{k}.npz'))
def solve4(c,k,s='normal',scale=None):
    if k==b33:return path3(c,allparams[k],s,scale)
    if k in controls4:return solver(c,k,s,scale)
    return sim4(c,proposals[k],s,scale)
def check(k,match=True):
    f=case4(k)
    try:
        seal4(f,k+'-check',{k:proposals[k]},dict(tests=[*tests,'native'],match=match,
           clock='沿袭原始对照的单移、旧仓阻塞、核心减仓半量、第三仓半量、去布油、94期原生起账。匹配用实际平均总名义较高一侧缩减双核申请，1.075起每次按差额修正，至多四次偏差0.1个百分点。匹配分段另用无息现金比例归因。'),[stage0,source4(k),D5,auditdir,checkdir(parent),newdir(b33)])
        boot();rows=[];ma=[]
        for s in tests:
            for c in cost:
                x=solve4(c,k,s);rows.append(saveone(f,k,c,s,x))
        if match:
            for c in cost:
                a=read4(c,k)
                for ref in controls4:
                    b=read4(c,ref);side=mean0(a)>mean0(b)
                    high,lo,name=(a,b,k)if side else(b,a,ref)
                    scale=1.075
                    for i in range(4):
                        gap=mean0(high)-mean0(lo)
                        if abs(gap)<=.001:break
                        scale=min(1.075,float(scale*(1-gap/(high['book'][:,6:8].sum(1).mean()/size))))
                        high=solve4(c,name,scale=scale)
                    gap=mean0(high)-mean0(lo);x,y=(high,b)if side else(a,high)
                    t=perf(x,y,0,1300);v=perf(y,y,0,1300)
                    ma.append(dict(key=k,cost=c,ref=ref,gap=gap,scaled=name,scale=scale,ok=int(abs(gap)<=.001),relative=t['relative'],cm=t['calmar']-v['calmar'],dd=t['dd']-v['dd'],events=t['n20'],baseEvents=v['n20'],gross=t['gross'],baseGross=v['gross'],cagr=t['cagr'],baseCagr=v['cagr']))
                    store(f/f'match-{c}-{ref}.npz',book=high['book'],nav=high['nav'],cal=high['cal'])
                    print(c,ref,round(gap,5),t['relative'],flush=True)
            rowsave(f,'matches.csv',ma)
        nt.prepare_native()
        for c in cost:rows.append(saveone(f,k,c,'native',solve4(c,k,'native')))
        rowsave(f,'index.csv',rows);finish(f,dict(orders=False,forward=0));print(verified(f))
    except Exception as exc:record_failure(f,exc);raise
def remove(k):
    f=remove4(k)
    try:
        assert k in main4
        a=proposals[k];plans={}
        for c in cost:
            v=edge(read4(c,k),read4(c,b33))
            plans[c]=sorted([tuple(g)for g in old.blocks if sum(v[g[0]:g[1]])>0],key=lambda b:-sum(v[b[0]:b[1]]))[:3]
        bests=sorted(set(w[0]for w in plans.values()if w))
        groups={c:[[w]for w in bests]+([plans[c]]if len(plans[c])>1 else [])for c in cost}
        seal4(f,'withdraw-'+k,{k:a},dict(events=groups,method='按13段相对JLS33的对数增量排名，取双成本最佳并集和各自前三。在该段撤销额度管理，恢复投票，不重置库存。整段撤销必须复原JLS33。'),[source4(k),stage0,auditdir])
        boot();out=[]
        for c in cost:
            z=sim4(c,a,off=[(0,1300)]);same4(z,c)
            for bands in groups[c]:
                x=sim4(c,a,off=bands);y=read4(c,b33);m=perf(x,y,0,1300)
                name=c+'-'+str(len(bands))+'-'+str(bands[0][0])+'.npz'
                store(f/name,**x)
                out.append(dict(key=k,cost=c,file=name,events=json.dumps(bands),count=len(bands),best=int(bands==plans[c][:1]),relative=m['relative'],calmarDelta=m['calmar']-perf(y,y,0,1300)['calmar'],cagr=m['cagr'],dd=m['dd'],n20=m['n20'],days=m['deep']))
                print(k,c,bands,m['relative'],flush=True)
        rowsave(f,'omit.csv',out);finish(f,dict(orders=False,forward=0));print(verified(f))
    except Exception as e:record_failure(f,e);raise
if __name__=='__main__':
    for key in sys.argv[1:]:
        if key.startswith('rm'):remove(key[2:])
        else:check(key)

