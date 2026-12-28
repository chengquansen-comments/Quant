"""Actual replays, restoring the JLR96 policy only in frozen independent blocks."""
from .z8_jls_stage import *
targetlist=['JLS33','JLS40','JLS41']
def cutbook(k):return place('withdraw-'+k.lower())
def withdraw(k):
    f=cutbook(k)
    try:
        assert k in targetlist
        a=allparams[k]
        assert a['sector']=='guarded'and a['age']==12 and a['vote'] and not a['brake']
        plans={}
        for c in cost:
            v=edge(look(c,k),look(c,parent));plans[c]=sorted([tuple(g)for g in old.blocks if sum(v[g[0]:g[1]])>0],key=lambda b:-sum(v[b[0]:b[1]]))[:3]
        bests=sorted(set(w[0]for w in plans.values()))
        groups={c:[[w]for w in bests]+([plans[c]]if len(plans[c])>1 else [])for c in cost}
        seal3(f,'withdraw-'+k,{k:a},dict(events=groups,method='先用13段对JLR96的相对对数净收益选正贡献最大的单段并取双成本并集，另撤各自前三正段。仅在该段将本次额度政策恢复为JLR96，不归零持仓或重置历史，完整再执行。数值取整同另档。',precision=note3),[stage0,dirs[k],D5,AU])
        boot();out=[]
        for c in cost:
            for bands in groups[c]:
                x=path3(c,a,off=bands);y=look(c,parent);m=perf(x,y,0,1300)
                name=c+'-'+str(len(bands))+'-'+str(bands[0][0])+'.npz'
                store(f/name,**x)
                out.append(dict(key=k,cost=c,file=name,events=json.dumps(bands),count=len(bands),best=int(bands==plans[c][:1]),relative=m['relative'],calmarDelta=m['calmar']-perf(y,y,0,1300)['calmar'],cagr=m['cagr'],dd=m['dd'],n20=m['n20']))
                print(k,c,bands,m['relative'],flush=True)
        rowsave(f,'omit.csv',out);finish(f,dict(orders=False,forward=0));print(verified(f))
    except Exception as exc:d.locally(fail,writer=writer)(f,exc);raise
if __name__=='__main__':
    for key in sys.argv[1:]:withdraw(key)

