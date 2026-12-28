"""Frozen adverse cases, matched gross via full reruns and ablations."""
from .z8_jlk_series import *
def case5(k):return folder5('test-'+k.lower())
def remove5(k):return folder5('withdraw-'+k.lower())
def read5(c,k,s='normal'):
    if k in ctrl:return ledger(c,k,s)
    if k=='JLS17':return lab4.prior33.look(c,k,s)
    f=site5(k)if s=='normal'else case5(k)
    return dict(np.load(f/f'{s}-{c}-{k}.npz'))
def solve5(c,k,s='normal',scale=None):
    if k in ctrl:return solver(c,k,s,scale)
    return run5(c,arms[k],s,scale)
def check(k,match=True):
    f=case5(k)
    try:
        lock(f,k+'-check',{k:arms[k]},dict(tests=[*tests,'native'],match=match,
           clock='沿袭原始对照的单移、旧仓阻塞、核心减仓半量、第三仓半量、去布油、94期原生起账。匹配用实际平均总名义较高一侧缩减双核申请，1.075起每次按差额修正，至多四次偏差0.1个百分点。匹配分段另用无息现金比例归因。'),[stage0,site5(k),D5,lab4.auditdir,checkdir(parent),D])
        boot();rows=[];ma=[]
        for s in tests:
            for c in cost:
                x=solve5(c,k,s);rows.append(saveone(f,k,c,s,x))
        if match:
            for c in cost:
                a=read5(c,k)
                for ref in ctrl:
                    b=read5(c,ref);side=mean0(a)>mean0(b)
                    high,lo,name=(a,b,k)if side else(b,a,ref)
                    scale=1.075
                    for i in range(4):
                        gap=mean0(high)-mean0(lo)
                        if abs(gap)<=.001:break
                        scale=min(1.075,float(scale*(1-gap/(high['book'][:,6:8].sum(1).mean()/size))))
                        high=solve5(c,name,scale=scale)
                    gap=mean0(high)-mean0(lo);x,y=(high,b)if side else(a,high)
                    t=perf(x,y,0,1300);v=perf(y,y,0,1300)
                    ma.append(dict(key=k,cost=c,ref=ref,gap=gap,scaled=name,scale=scale,ok=int(abs(gap)<=.001),relative=t['relative'],cm=t['calmar']-v['calmar'],dd=t['dd']-v['dd'],days=t['deep'],baseDays=v['deep'],events=t['n20'],baseEvents=v['n20'],gross=t['gross'],baseGross=v['gross'],cagr=t['cagr'],baseCagr=v['cagr']))
                    store(f/f'match-{c}-{ref}.npz',book=high['book'],nav=high['nav'],cal=high['cal'])
                    print(c,ref,round(gap,5),t['relative'],flush=True)
            rowsave(f,'matches.csv',ma)
        nt.prepare_native()
        for c in cost:rows.append(saveone(f,k,c,'native',solve5(c,k,'native')))
        rowsave(f,'index.csv',rows);finish(f,dict(orders=False,forward=0));print(verified(f))
    except Exception as exc:record_failure(f,exc);raise

counter={'JLS57':'JLS57-C0','JLS58':'JLS58-C0','JLS59':'JLS17','JLS60':'JLS58-C0'}
def mixed(c,a,off,f,label):
    sv=semi5.sv
    semi5.schemes.update({k:semi5.bearspec['guarded'] for k in ['bridge','guarded']})
    sv.rules.update({k:sv.design('middle',up=1.4,gross=.95,down=.5)|dict(mode=k) for k in ['bridge','guarded']})
    fn=sv.bind(sv.runone,vector=sv.bind(semi5.vector,direction=compact))
    plan={d34[i]:'guarded'for l,h in off for i in range(l,h)}
    v=fn((c,'bridge','normal',plan))
    store(f/f'{c}-{label}.npz',x=v['x'][-1301:],e=v['exp'][-1301:])
    leg=d.locally(industry.__wrapped__,V=f)
    return d.locally(run5,sector5=leg)(c,a|dict(se=label))
def remove(k):
    f=remove5(k);ref=counter[k];a=arms[k]
    try:
        plans={}
        for c in cost:
            v=edge(read5(c,k),read5(c,ref))
            plans[c]=sorted([tuple(g)for g in old.blocks if sum(v[g[0]:g[1]])>0],key=lambda b:-sum(v[b[0]:b[1]]))[:3]
        bests=sorted(set(w[0]for w in plans.values()if w))
        groups={c:[[w]for w in bests]+([plans[c]]if len(plans[c])>1 else [])for c in cost}
        lock(f,'withdraw-'+k,{k:a,ref:arms[ref]if ref in arms else policy5(vote=False)},dict(events=groups,method='13段按机制对照排序，最大段按双成本并集交叉撤销，前三按各自排序。57/58/60只撤新增干预，不归零库存。59在对应时段恢复原方向许可，单独重算行业和全组合。用JLS17同结构方向对照。若无正段不虚构撤回。'),[D,site5(k),lab4.auditdir,site5(ref)if ref in arms else lab4.prior33.dirs[ref]])
        boot();out=[]
        if k=='JLS59':semi5.sv.boot37()
        for c in cost:
            y=read5(c,ref)
            def restore(bands,label):
                if k=='JLS59':return mixed(c,a,bands,f,label)
                return run5(c,a,off=bands)
            z=restore([(0,1300)],'full')
            for key in ['book','goal','cal','nav','limits']:
                np.testing.assert_allclose(z[key],y[key],atol=1e-6,rtol=1e-9)
            for i,bands in enumerate(groups[c]):
                x=restore(bands,'segment'+str(i));m=perf(x,y,0,1300)
                name=c+'-'+str(i)+'.npz';store(f/name,**x)
                out.append(dict(key=k,cost=c,ref=ref,file=name,events=json.dumps(bands),count=len(bands),best=int(bands==plans[c][:1]),relative=m['relative'],calmarDelta=m['calmar']-perf(y,y,0,1300)['calmar'],cagr=m['cagr'],dd=m['dd'],n20=m['n20'],days=m['deep']))
                print(k,c,bands,m['relative'],flush=True)
        if out:rowsave(f,'omit.csv',out)
        finish(f,dict(orders=False,forward=0,withdrawals=len(out)));print(verified(f))
    except Exception as e:record_failure(f,e);raise
if __name__=='__main__':
    for key in sys.argv[1:]:
        if key.startswith('rm'):remove(key[2:])
        else:check(key)

