"""Matched accounts and cohort withdrawals with the same risk transitions."""
from .z8_jlf_cycle import *
def tcase(k):return path6('test-'+k.lower())
def rcase(k):return path6('rm-'+k.lower())
def read6(c,k,s='normal'):
    if k in ctrl:return ledger(c,k,s)
    f=(stopdir if k in cohorts else index6(k))if s=='normal'else tcase(k)
    return dict(np.load(f/f'{s}-{c}-{k}.npz'))
def solve6(c,k,s='normal',scale=None):
    if k in ctrl:return solver(c,k,s,scale)
    return replay6(c,models[k],s,scale)
def selection():
    def cm(c,k):
        v=read6(c,k)['nav'];return gate0.engine.nav_stats(v,d34)['calmar']
    scores={k:[cm(c,k)for c in cost]for k in models if k!='JLS61-R'}
    key=max(scores,key=lambda k:min(scores[k]))
    return list(dict.fromkeys(mains+([key] if all(cm(c,key)>cm(c,parent)for c in cost)else [])))
def check(k,match=True):
    f=tcase(k)
    try:
        lock6(f,k+'-check',{k:models[k]},dict(tests=[*tests,'native'],match=match,counts=size6(models[k]),
           clock='沿袭原始对照的单移、旧仓阻塞、核心减仓半量、第三仓半量、去布油、94期原生起账。匹配用实际平均总名义较高一侧缩减双核申请，1.075起每次按差额修正，至多四次偏差0.1个百分点。匹配分段另用无息现金比例归因。'),[stage0,index6(k),D5,lab5.auditdir,checkdir(parent),attr])
        boot();rows=[];ma=[]
        for s in tests:
            for c in cost:
                x=solve6(c,k,s);rows.append(saveone(f,k,c,s,x))
        if match:
            for c in cost:
                a=read6(c,k)
                for ref in ctrl:
                    b=read6(c,ref);side=mean0(a)>mean0(b)
                    high,lo,name=(a,b,k)if side else(b,a,ref)
                    scale=1.075
                    for i in range(4):
                        gap=mean0(high)-mean0(lo)
                        if abs(gap)<=.001:break
                        scale=min(1.075,float(scale*(1-gap/(high['book'][:,6:8].sum(1).mean()/size))))
                        high=solve6(c,name,scale=scale)
                    gap=mean0(high)-mean0(lo);x,y=(high,b)if side else(a,high)
                    t=perf(x,y,0,1300);v=perf(y,y,0,1300)
                    ma.append(dict(key=k,cost=c,ref=ref,gap=gap,scaled=name,scale=scale,ok=int(abs(gap)<=.001),relative=t['relative'],cm=t['calmar']-v['calmar'],dd=t['dd']-v['dd'],days=t['deep'],baseDays=v['deep'],events=t['n20'],baseEvents=v['n20'],gross=t['gross'],baseGross=v['gross'],cagr=t['cagr'],baseCagr=v['cagr']))
                    store(f/f'match-{c}-{ref}.npz',book=high['book'],nav=high['nav'],cal=high['cal'])
                    print(c,ref,round(gap,5),t['relative'],flush=True)
            rowsave(f,'matches.csv',ma)
        nt.prepare_native()
        for c in cost:rows.append(saveone(f,k,c,'native',solve6(c,k,'native')))
        rowsave(f,'index.csv',rows);finish(f,dict(orders=False,forward=0));print(verified(f))
    except Exception as exc:record_failure(f,exc);raise

def withdraw(k):
    f=rcase(k);a=models[k];plans={}
    for c in cost:
        net=edge(read6(c,k),read6(c,parent))
        plans[c]=sorted([tuple(g)for g in old.blocks if sum(net[g[0]:g[1]])>0],key=lambda b:-sum(net[b[0]:b[1]]))[:3]
    bests=sorted(set(w[0]for w in plans.values()if w))
    groups={c:[[w]for w in bests]+([plans[c]]if len(plans[c])>1 else [])for c in cost}
    try:
        lock6(f,k+'-remove',{k:a},dict(events=groups,method='13段相对原版对数终值增益选正段，最大段取双成本并集，前三按各自成本。撤回期间恢复JLR96的连续均龄、第三仓许可及351，保留所有路径库存。刻意全期撤销必须复原原版。不足则明确记缺。'),[attr,D5,index6(k)])
        boot();out=[]
        for c in cost:
            y=ledger(c,parent)
            z=replay6(c,a,off=[(0,1300)]);checkparent(z,c)
            for i,bands in enumerate(groups[c]):
                x=replay6(c,a,off=bands);m=perf(x,y,0,1300)
                name=c+'-'+str(i)+'.npz';store(f/name,**x)
                out.append(dict(key=k,cost=c,ref=parent,file=name,events=json.dumps(bands),count=len(bands),best=int(bands==plans[c][:1]),relative=m['relative'],calmarDelta=m['calmar']-perf(y,y,0,1300)['calmar'],cagr=m['cagr'],dd=m['dd'],n20=m['n20'],days=m['deep']))
                print(k,c,bands,m['relative'],flush=True)
        if out:rowsave(f,'omit.csv',out)
        finish(f,dict(orders=False,forward=0,withdrawals=len(out)));print(verified(f))
    except Exception as e:record_failure(f,e);raise
if __name__=='__main__':
    for k in sys.argv[1:]:
        if k=='extra':
            print(selection(),flush=True)
            for n in selection()[3:]:
                check(n);withdraw(n)
        elif k.startswith('rm'):withdraw(k[2:])
        else:check(k)

