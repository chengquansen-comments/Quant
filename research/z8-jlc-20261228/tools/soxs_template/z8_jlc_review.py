"""Validation on a complete book, with chronological re-computation of mutated policies."""
from .z8_jlc_follow import *
from .z8_jlc_semi import advance
from .z8_jyp06_replay import compare
mains7=['JLC33','JLC37','JLC24','JLC38','JLC41']
def check(k,match=True):
    f=tcase(k)
    try:
        seal7(f,k+'-check',{k:all7[k]},dict(tests=[*tests,'native'],match=match,counts=units7(all7[k]),
           clock='沿袭原始对照的单移、旧仓阻塞、核心减仓半量、第三仓半量、去布油、94期原生起账。匹配用实际平均总名义较高一侧缩减双核申请，1.075起每次按差额修正，至多四次偏差0.1个百分点。匹配分段另用无息现金比例归因。'),[stage0,folder(k),D5,prev6.auditdir,checkdir(parent),P7,C7,V7])
        boot();rows=[];ma=[]
        for s in tests:
            for c in cost:
                x=solver7(c,k,s);rows.append(saveone(f,k,c,s,x))
        if match:
            for c in cost:
                a=view7(c,k)
                for ref in ctrl:
                    b=view7(c,ref);side=mean0(a)>mean0(b)
                    high,lo,name=(a,b,k)if side else(b,a,ref)
                    scale=1.075
                    for i in range(4):
                        gap=mean0(high)-mean0(lo)
                        if abs(gap)<=.001:break
                        scale=min(1.075,float(scale*(1-gap/(high['book'][:,6:8].sum(1).mean()/size))))
                        high=solver7(c,name,scale=scale)
                    gap=mean0(high)-mean0(lo);x,y=(high,b)if side else(a,high)
                    t=perf(x,y,0,1300);v=perf(y,y,0,1300)
                    ma.append(dict(key=k,cost=c,ref=ref,gap=gap,scaled=name,scale=scale,ok=int(abs(gap)<=.001),relative=t['relative'],cm=t['calmar']-v['calmar'],dd=t['dd']-v['dd'],days=t['deep'],baseDays=v['deep'],events=t['n20'],baseEvents=v['n20'],gross=t['gross'],baseGross=v['gross'],cagr=t['cagr'],baseCagr=v['cagr']))
                    store(f/f'match-{c}-{ref}.npz',book=high['book'],nav=high['nav'],cal=high['cal'])
                    print(c,ref,round(gap,5),t['relative'],flush=True)
            rowsave(f,'matches.csv',ma)
        nt.prepare_native()
        for c in cost:rows.append(saveone(f,k,c,'native',solver7(c,k,'native')))
        rowsave(f,'index.csv',rows);finish(f,dict(orders=False,forward=0));print(verified(f))
    except Exception as exc:record_failure(f,exc);raise


def withdraw(k):
    f=rcase(k);a=all7[k];cr,se,th=a;plans={}
    for c in cost:
        net=edge(view7(c,k),view7(c,parent))
        plans[c]=sorted([tuple(g)for g in old.blocks if sum(net[g[0]:g[1]])>0],key=lambda b:-sum(net[b[0]:b[1]]))[:3]
    bests=sorted(set(w[0]for w in plans.values()if w))
    groups={c:[[w]for w in bests]+([plans[c]]if len(plans[c])>1 else [])for c in cost}
    try:
        seal7(f,k+'-remove',{k:a},dict(events=groups,method='13段相对母版对数增量，主压最佳交叉撤回并分别撤前三正段。单项与联合全部回到母版，恢复原V7状态、币种与第三仓按分数计量，保留真实路径当日以前的存量及费用。'),[D5,folder(k),V7,C7,P7])
        boot();out=[]
        if se!='exact':
            fn=boot7()
            if se=='merge':
                sv.rules['merge']=sv.design('middle',up=1.4,gross=.95,down=.5)|dict(mode='merge')
                from .z8_jlc_semi import compact_vector
                def mixed(policy):
                    def new_mode(k,r,weak,prior,cold):
                        if k=='merge':return merge5.unify(k,r,weak,'TOP' if prior=='T'else None,cold)
                        return advance('exact',r,weak,prior,cold)
                    return d.locally(compact_vector,methods=methods|dict(merge='前轮合并'),advance=new_mode)(policy)
                # Restore the archived pre-start direction during warm-up.
                def vector(policy):
                    def get(symbol,signals,opts):
                        orig=sv.bind(vsource.vector,direction=vsource.rule)(policy)(symbol,signals,opts)
                        v=mixed(policy)(symbol,signals,opts)
                        return {d:(v[d] if policy(d)['mode']in ('merge','exact')else orig[d])for d in signals}
                    return get
                fn=sv.bind(sv.runone,vector=vector)
        def custom(c,bands,ix):
            if se=='exact':return None
            switch={d34[t]:'exact'for l,h in bands for t in range(l,h)}
            x=fn((c,se,'normal',switch))
            name='semi'+str(ix)
            store(f/f'{c}-{name}.npz',x=x['x'][-1301:],e=x['exp'][-1301:])
            return d.locally(industry.__wrapped__,V=f)(c,name)
        def case(c,bands,ix):
            v=custom(c,bands,ix)
            if cr=='exact':return play7(c,a,omit=bands,custom=v)
            # Crypto facts run on daily dates. Preserve the warm-up and regime exits.
            replace=[(d34[l],d34[h])for l,h in bands]
            sig=compact(shrink(jm.data0()[0]),cr,replace);weights=targets(c,sig)
            runner=d.locally(original7.play7,coin=lambda *args:weights)
            return runner(c,a,omit=bands,custom=v)
        for c in cost:
            y=ledger(c,parent)
            compare(case(c,[(0,1300)],'all'),y)
            compare(case(c,[],'none'),view7(c,k))
            for i,bands in enumerate(groups[c]):
                x=case(c,bands,i);m=perf(x,y,0,1300)
                name=c+'-'+str(i)+'.npz';store(f/name,**x)
                out.append(dict(key=k,cost=c,ref=parent,file=name,events=json.dumps(bands),count=len(bands),best=int(bands==plans[c][:1]),relative=m['relative'],calmarDelta=m['calmar']-perf(y,y,0,1300)['calmar'],cagr=m['cagr'],dd=m['dd'],n20=m['n20'],days=m['deep']))
                print(k,c,bands,m['relative'],flush=True)
        if out:rowsave(f,'omit.csv',out)
        finish(f,dict(orders=False,forward=0,withdrawals=len(out)));print(verified(f))
    except Exception as e:record_failure(f,e);raise
if __name__=='__main__':
    for k in sys.argv[1:]:
        if k.startswith('rm'):withdraw(k[2:])
        else:check(k)

