"""Matched controls and precommitted withdrawal replays for the promotion review."""
from .z8_jyp_integrate import *
checkp=here('controls')
def run():
    hashes={p.name:digest(p)for p in sorted(rootp.glob('normal-*.npz'))}
    assert len(hashes)==26
    openp(checkp,'controls',dict(protocol=digest(rootp/'protocol.json'),verified_normals=hashes,detail='撤回只停本轮修复和组合额外限制，不强换持仓。保留各自均龄与方向模块。首项撤回全部13段。其余撤回每个成本对J01和JY33L及双成本共同最佳段，取并集。配平不看收益。'))
    boot();eq=[];drop=[];cache={}
    for k in labels:
        focus=set()
        for ref in ['J01','JY33L']:
            score={c:edge(loadp1(c,k),parent(c,ref))for c in cost}
            for panel in [[c]for c in cost]+[cost]:
                focus.add(max(old.blocks,key=lambda q:min(score[c][q[0]:q[1]].sum()for c in panel))[0])
        if k==labels[0]:focus={l for l,_ in old.blocks}
        for c in cost:
            a=loadp1(c,k)
            for ref in ['J01','JY33L']:
                b=parent(c,ref);left=avg34(a)>avg34(b)
                q,y,big=(a,b,k)if left else(b,a,ref)
                scale=1. if big=='J01'else 1.075
                cap=scale;gap=avg34(q)-avg34(y)
                for step in range(4):
                    if abs(gap)<=.001:break
                    tmp=[(abs(avg34(z)-avg34(y)),sc,z)for(cc,ww,sc),z in cache.items()if cc==c and ww==big]
                    if tmp and min(tmp)[0]<=.001:
                        _,scale,q=min(tmp);gap=avg34(q)-avg34(y);break
                    scale=float(min(cap,scale*(1-gap/(q['book'][:,6:8].sum(1).mean()/size))))
                    if big=='J01':q=build(c,big,scale=scale)
                    elif big=='JY33L':q=run34(c,big,scale=scale)
                    else:q=calc(c,big,scale=scale)
                    cache[c,big,scale]=q;gap=avg34(q)-avg34(y)
                f=f'match-{c}-{k}-{ref}.npz';store(checkp/f,nav=q['nav'],cal=q['cal'],book=q['book'])
                x0,y0=(q,b)if left else(a,q)
                for ph,l,h in spans:
                    p=funds.core.stats(x0,y0,l,h);r=funds.core.stats(y0,y0,l,h)
                    eq.append(dict(cost=c,key=k,ref=ref,phase=ph,file=f,scaled=big,scale=scale,gap=gap,ok=int(abs(gap)<=.001),relative=p['relative'],ddDelta=p['dd']-r['dd'],calmarDelta=p['calmar']-r['calmar']))
                print('equal',k,c,ref,gap,flush=True)
            for l,h in old.blocks:
                if l not in focus:continue
                x=calc(c,k,off=[(l,h)])
                np.testing.assert_allclose(x['nav'][:l+1],a['nav'][:l+1],rtol=1e-10)
                f=f'omit-{c}-{k}-{l}.npz';store(checkp/f,nav=x['nav'],cal=x['cal'],book=x['book'],policy=x['policy'])
                for ref in ['J01','JY33L']:
                    y=parent(c,ref);diff=edge(a,y);u=funds.core.stats(x,y,0,1300);r=funds.core.stats(y,y,0,1300)
                    drop.append(dict(cost=c,key=k,start=l,end=h,file=f,ref=ref,best=int(l==max(old.blocks,key=lambda q:diff[q[0]:q[1]].sum())[0]),gain=diff[l:h].sum(),relative=u['relative'],ddDelta=u['dd']-r['dd'],calmarDelta=u['calmar']-r['calmar']))
    rowsave(checkp,'equal.csv',eq);rowsave(checkp,'withdraw.csv',drop)
    finish(checkp,dict(paths=len(eq)//3+len(drop)//2,qualified=[],orders=False,forward=0));print(verified(checkp))
if __name__=='__main__':run()

