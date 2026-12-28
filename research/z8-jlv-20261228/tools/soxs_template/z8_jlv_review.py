"""Independent execution checks and full stateful reversals."""
from .z8_jlv_series import *
def tcase(k):return path8('test-'+k.lower())
def rcase(k,ref=mother):return path8('withdraw-'+k.lower()+('-96' if ref==parent else ''))
def view8(c,k,s='normal'):
    if k in refs:return last7.look(c,k,s)
    f=origin(k) if s=='normal'else tcase(k)
    return dict(np.load(f/f'{s}-{c}-{k}.npz'))
def solve8(c,k,s='normal',scale=None):
    if k in refs:return last7.solver7(c,k,s,scale)
    return allocate(c,arms8[k],s,scale)
def leaders():
    score=lambda k:np.array([gate0.engine.nav_stats(view8(c,k)['nav'],d34)['calmar']for c in cost])
    b=score(parent);anchor=score(mother)
    scores={k:score(k)for k in arms8}
    eligible=[k for k,z in scores.items()if np.all(z>b+1e-10)]
    if not eligible:eligible=[k for k,z in scores.items()if count8(arms8[k])['goal']and not np.allclose(z,anchor,rtol=1e-10,atol=1e-10)]
    pick=max(eligible,key=lambda k:min(scores[k]))
    return list(dict.fromkeys([*main8,pick])),pick
def check(k,match=True):
    f=tcase(k)
    try:
        lock8(f,k+'-check',{k:arms8[k]},dict(tests=[*tests,'native'],match=match,counts=count8(arms8[k]),
           clock='沿袭原始对照的单移、旧仓阻塞、核心减仓半量、第三仓半量、去布油、94期原生起账。匹配用实际平均总名义较高一侧缩减双核申请，1.075起每次按差额修正，至多四次偏差0.1个百分点。匹配分段另用无息现金比例归因。'),[stage0,origin(k),D5,last7.auditdir,P8,sm,cy])
        boot();rows=[];ma=[]
        for s in tests:
            for c in cost:
                x=solve8(c,k,s);rows.append(saveone(f,k,c,s,x))
        if match:
            for c in cost:
                a=view8(c,k)
                for ref in refs:
                    b=view8(c,ref);side=mean0(a)>mean0(b)
                    high,lo,name=(a,b,k)if side else(b,a,ref)
                    scale=1.075
                    for i in range(4):
                        gap=mean0(high)-mean0(lo)
                        if abs(gap)<=.001:break
                        scale=min(1.075,float(scale*(1-gap/(high['book'][:,6:8].sum(1).mean()/size))))
                        high=solve8(c,name,scale=scale)
                    gap=mean0(high)-mean0(lo);x,y=(high,b)if side else(a,high)
                    t=perf(x,y,0,1300);v=perf(y,y,0,1300)
                    ma.append(dict(key=k,cost=c,ref=ref,gap=gap,scaled=name,scale=scale,ok=int(abs(gap)<=.001),relative=t['relative'],cm=t['calmar']-v['calmar'],dd=t['dd']-v['dd'],days=t['deep'],baseDays=v['deep'],events=t['n20'],baseEvents=v['n20'],gross=t['gross'],baseGross=v['gross'],cagr=t['cagr'],baseCagr=v['cagr']))
                    store(f/f'match-{c}-{ref}.npz',book=high['book'],nav=high['nav'],cal=high['cal'])
                    print(c,ref,round(gap,5),t['relative'],flush=True)
            rowsave(f,'matches.csv',ma)
        nt.prepare_native()
        for c in cost:rows.append(saveone(f,k,c,'native',solve8(c,k,'native')))
        rowsave(f,'index.csv',rows);finish(f,dict(orders=False,forward=0));print(verified(f))
    except Exception as exc:record_failure(f,exc);raise



def withdraw(k,ref=mother):
    f=rcase(k,ref);a=arms8[k];cr,se,vote=a;plans={}
    for c in cost:
        net=edge(view8(c,k),view8(c,ref))
        plans[c]=sorted([tuple(g) for g in old.blocks if sum(net[g[0]:g[1]])>0],key=lambda b:-sum(net[b[0]:b[1]]))[:3]
    bests=sorted(set(w[0]for w in plans.values()if w))
    groups={c:[[w] for w in bests]+([plans[c]]if len(plans[c])>1 else [])for c in cost}
    try:
        lock8(f,k+'-omit-'+ref,{k:a},dict(events=groups,reference=ref,method='按13段对数增益选最大正段，双成本交叉撤销，另撤前三。撤销时恢复对应参照全部动作并续算状态。对JLC38保持第三仓本金计量，对JLR96恢复原强度。逐项比对全部撤回和完全不撤回。'),[origin(k),D7,D5,sm,cy,P8])
        boot();rows=[]
        revert='exact'if ref==parent else 'unified50'
        if se!=revert:fn,_=sem.engine8()
        def path(c,bands,seq):
            custom=weights=None
            if se!=revert:
                switch={d34[i]:revert for l,h in bands for i in range(l,h)}
                z=fn((c,se,'normal',switch));tag='semi'+seq
                store(f/f'{c}-{tag}.npz',x=z['x'][-1301:],e=z['exp'][-1301:])
                custom=d.locally(industry.__wrapped__,V=f)(c,tag)
            if cr!='same':
                dates=[(d34[l]if l else '0001-01-01',d34[h]if h<1300 else '9999-12-31')for l,h in bands]
                cols=cm.unified(minimal_panel(),cr,dates)
                weights=asset7.targets(c,cols)
            if ref==parent:
                return allocate(c,a,off=bands,coin_override=weights,leg_override=custom)
            # The 351 schedule reverts independently. Do not switch back to tanh sizing here.
            src=only(inspect.getsource(allocate),'s,scale,omit=off,custom=leg_override','s,scale,omit=(),custom=leg_override')
            ns=dict(allocate.__globals__);exec(compile(src,'<JLC38 revert>','exec'),ns)
            return ns['allocate'](c,a,off=bands,coin_override=weights,leg_override=custom)
        for c in cost:
            y=view8(c,ref)
            compare(path(c,[(0,1300)],'all'),y)
            compare(path(c,[],'none'),view8(c,k))
            for j,bands in enumerate(groups[c]):
                x=path(c,bands,str(j));m=perf(x,y,0,1300)
                name=f'{c}-{j}.npz';store(f/name,**x)
                rows.append(dict(key=k,cost=c,file=name,ref=ref,events=json.dumps(bands),count=len(bands),best=int(bands==plans[c][:1]),relative=m['relative'],calmarDelta=m['calmar']-perf(y,y,0,1300)['calmar'],cagr=m['cagr'],dd=m['dd'],n20=m['n20'],days=m['deep']))
                print(k,c,bands,m['relative'],flush=True)
        if rows:rowsave(f,'omit.csv',rows)
        finish(f,dict(orders=False,forward=0,withdrawals=len(rows)));print(verified(f))
    except Exception as e:record_failure(f,e);raise
if __name__=='__main__':
    for k in sys.argv[1:]:
        if k=='extra':
            names,key=leaders()
            print(names,key,flush=True)
            if key not in main8:check(key);withdraw(key)
            withdraw(key,parent)
        elif k.startswith('rm'):withdraw(k[2:])
        else:check(k)

