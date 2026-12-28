"""Post hoc follow-up. Hold the first guard unchanged, only remove the emergency override."""
from .z8_jyp_lock_extra_r1 import *
def challenge(k):
    y=dest('follow-'+k.lower())
    main=alt[k];full=exfolder(k)
    postseal(y,'follow-'+k,dict(observed=verified(full),matched=verified(M),plan='追加对照。先按审批无缺口与回撤复核，再与J01、JYP01和JY33L平均名义配平。撤回对首版最有利的整个共同区段，同时保留首版对新增的限制。仅反证，不得晋升。'))
    boot();eq=[];ab=[]
    source=emergency()
    scores={}
    for c in cost:
        a=dict(np.load(full/f'normal-{c}-{k}.npz'))
        scores[c]=edge(a,read5(c,main))
    groups={max(old.blocks,key=lambda q:v[q[0]:q[1]].sum())[0]for v in scores.values()}
    for c in cost:
        a=dict(np.load(full/f'normal-{c}-{k}.npz'))
        for ref in ['J01','JYP01','JY33L',main]:
            b=read5(c,ref)
            if ref==main:
                x=a;scale=1.075
            elif ref=='J01':
                b=dict(np.load(M/f'{c}-{main}-J01.npz'));x=a
                scale=float(next(t['scale']for t in data(M,'equal')if t['key']==main and t['cost']==c and t['ref']=='J01'))
            else:
                scale=1.075;x=a
                for step in range(4):
                    gap=avg34(x)-avg34(b)
                    if abs(gap)<=.001:break
                    scale=min(1.075,scale*(1-gap/(x['book'][:,6:8].sum(1).mean()/size)))
                    x=d.locally(sim5,Valve=source)(c,main,scale=float(scale))
                store(y/f'{c}-{ref}.npz',nav=x['nav'],cal=x['cal'],book=x['book'])
            u=funds.core.stats(x,b,0,1300);r=funds.core.stats(b,b,0,1300)
            gap=avg34(x)-avg34(b)
            eq.append(dict(key=k,cost=c,ref=ref,scale=scale,gap=gap,ok=int(abs(gap)<=.001),relative=u['relative'],calmarDelta=u['calmar']-r['calmar'],ddDelta=u['dd']-r['dd']))
            print(eq[-1],flush=True)
        for l,h in old.blocks:
            if l not in groups:continue
            class Except(source):
                def apply(self,i,*args):
                    return (Valve.apply if l<=i<h else source.apply)(self,i,*args)
            v=d.locally(sim5,Valve=Except)(c,main)
            np.testing.assert_allclose(v['nav'][:l+1],a['nav'][:l+1],rtol=1e-10)
            store(y/f'{c}-omit-{l}.npz',nav=v['nav'],cal=v['cal'],book=v['book'],decision=v['decision'])
            q=read5(c,main)
            ab.append(dict(key=k,cost=c,ref=main,start=l,end=h,relative=v['nav'][-1]/q['nav'][-1]-1,calmarDelta=funds.core.stats(v,q,0,1300)['calmar']-funds.core.stats(q,q,0,1300)['calmar']))
    rowsave(y,'equal.csv',eq);rowsave(y,'omit.csv',ab);finish(y,dict(orders=False,qualified=[]));print(verified(y))
if __name__=='__main__':challenge(sys.argv[1])

