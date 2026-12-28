"""Frozen interventions and same-exposure controls against the original accounts."""
from .z8_jyp_lock import *
B=dest('withdraw')
def run():
    seal5(B,'withdraw',dict(main=digest(L/'protocol.json'),n=len(old.blocks),test='整期撤销新的V7限制，回到原母版的风险审批。其他状态和已持数量不断开。原始开账重放，逐段存净值、日历、三仓账和新申请。'))
    boot();idx=[]
    for k,c in product(lead,cost):
        b=loadp1(c,mapping[k])
        for l,h in old.blocks:
            a=sim5(c,k,off=[(l,h)])
            assert np.all(a['decision'][l:h,5]==1.)
            f=f'{c}-{k}-{l}.npz';store(B/f,**{t:a[t]for t in ['nav','cal','book','decision']})
            idx.append(dict(key=k,cost=c,start=l,end=h,file=f,relative=a['nav'][-1]/b['nav'][-1]-1))
        print(k,c,flush=True)
    rowsave(B,'index.csv',idx);finish(B,dict(orders=False,paths=len(idx)));print(verified(B))
def match():
    bound={f.name:digest(f)for f in L.glob('normal-*.npz')}
    assert len(bound)==28
    seal5(M,'match',dict(main=digest(L/'protocol.json'),inputs=bound,condition='按两边实际平均名义，缩申请较高者。4次上限，0.10点容差。也列相同倍率的未配平结果。'))
    boot();cache={};rows=[]
    for c,k in product(cost,lead):
        for ref in ['J01','JY33L','JYP01',mapping[k]]:
            a=read5(c,k);b=loadp1(c,ref)
            left=avg34(a)>avg34(b)
            q,y,big=(a,b,k)if left else(b,a,ref)
            cap=scale=1. if big=='J01'else 1.075
            gap=avg34(q)-avg34(y);initial=gap
            for i in range(4):
                if abs(gap)<=.001:break
                tmp=[(abs(avg34(z)-avg34(y)),sc,z)for(cc,ww,sc),z in cache.items()if cc==c and ww==big]
                if tmp and min(tmp)[0]<=.001:
                    _,scale,q=min(tmp);gap=avg34(q)-avg34(y);break
                scale=float(min(cap,scale*(1-gap/(q['book'][:,6:8].sum(1).mean()/size))))
                if big=='J01':q=build(c,big,scale=scale)
                elif big=='JY33L':q=run34(c,big,scale=scale)
                elif big in lead:q=sim5(c,big,scale=scale)
                else:q=calc(c,big,scale=scale)
                cache[c,big,scale]=q;gap=avg34(q)-avg34(y)
            f=f'{c}-{k}-{ref}.npz';store(M/f,nav=q['nav'],cal=q['cal'],book=q['book'])
            x0,y0=(q,b)if left else(a,q)
            for ph,l,h in spans:
                p=funds.core.stats(x0,y0,l,h);r=funds.core.stats(y0,y0,l,h)
                rows.append(dict(cost=c,key=k,ref=ref,phase=ph,file=f,scaled=big,scale=scale,initial=initial,gap=gap,ok=int(abs(gap)<=.001),relative=p['relative'],ddDelta=p['dd']-r['dd'],calmarDelta=p['calmar']-r['calmar']))
            print(f,scale,gap,flush=True)
    rowsave(M,'equal.csv',rows);finish(M,dict(paths=len(rows)//3,orders=False));print(verified(M))
if __name__=='__main__':(match if sys.argv[1]=='match'else run)()

