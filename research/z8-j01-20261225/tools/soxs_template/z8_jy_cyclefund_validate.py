"""JY34-37. Fixed frictions. Historical interventions disabled on one whole group only."""
from .z8_jy_cyclefund import *
fr34=loc34('stress');ab34=loc34('omit');eq34=loc34('equal')
def get34(c,k,s='normal'):
    if k in refs:
        if s!='native':return ancestor(c,k,s)
        f=F33/f'{c}-{k}-native.npz'if k=='JY33L'else L28/f'{c}-{k}.npz'
    elif s=='native':f=base34/f'native-{c}-{k}.npz'
    elif s=='normal':f=base34/f'{c}-{k}.npz'
    else:f=fr34/f'{s}-{c}-{k}.npz'
    return dict(np.load(f))
avg34=lambda x:x['book'][:,8].mean()/size
def validate(part):
    out=dict(stress=fr34,omit=ab34,equal=eq34)[part]
    begin34(out,part,dict(cycle=digest(base34/'protocol.json'),modes=tests if part=='stress'else part,notes='正常版本固定，附加逐13段撤回对33L，平均名义对J01和33L配平，执行均同情景比较。母版无本轮新机制，逐期复核。'))
    rows=[];boot()
    if part=='stress':
        for s,c,k in product(tests,cost,['JY33L',*branches]):
            x=run34(c,k,s)
            if k=='JY33L':np.testing.assert_allclose(x['nav'],ancestor(c,k,s)['nav'],rtol=1e-9)
            f=f'{s}-{c}-{k}.npz';store(out/f,**x)
            rows.append(dict(case=s,cost=c,key=k,file=f));print(f,flush=True)
    elif part=='omit':
        for k,c in product(branches,cost):
            y=get34(c,k);b=ancestor(c,'JY33L');j0=ancestor(c,'J01')
            for l,h in old.blocks:
                x=run34(c,k,off=[(l,h)])
                np.testing.assert_allclose(x['nav'][:l+1],y['nav'][:l+1],rtol=1e-10)
                f=f'{c}-{k}-{l}.npz';store(out/f,nav=x['nav'],cal=x['cal'],book=x['book'],policy=x['policy'])
                rows.append(dict(cost=c,key=k,start=l,end=h,file=f,change=edge(y,b)[l:h].sum(),vsJ=edge(y,j0)[l:h].sum(),relative=x['nav'][-1]/j0['nav'][-1]-1,vs33=x['nav'][-1]/b['nav'][-1]-1,calmar=funds.core.stats(x,j0,0,1300)['calmar'],base=funds.core.stats(j0,j0,0,1300)['calmar'],parent=funds.core.stats(b,b,0,1300)['calmar']))
            print(c,k,flush=True)
    else:
        cache={}
        for c,k,ref in product(cost,branches,['J01','JY33L','JY31D']):
            a,b=get34(c,k),ancestor(c,ref)
            side=avg34(a)>avg34(b)
            x,y,big=(a,b,k) if side else(b,a,ref)
            scale=1. if big=='J01'else 1.075
            q=x;gap=avg34(x)-avg34(y)
            for step in range(4):
                if abs(gap)<=.001:break
                if step==0:
                    tmp=[(abs(avg34(z)-avg34(y)),sc,z)for(cc,ww,sc),z in cache.items()if cc==c and ww==big]
                    if tmp and min(tmp)[0]<=.001:
                        _,scale,q=min(tmp);gap=avg34(q)-avg34(y);break
                scale=float(min(1. if big=='J01'else 1.075,scale*(1-gap/(q['book'][:,6:8].sum(1).mean()/size))))
                q=build(c,big,scale=scale)if big in ('J01','JY31D')else run34(c,big,scale=scale)
                cache[c,big,scale]=q;gap=avg34(q)-avg34(y)
            f=f'{c}-{k}-{ref}.npz';store(out/f,nav=q['nav'],cal=q['cal'],book=q['book'])
            x0,y0=(q,b)if side else(a,q)
            for ph,l,h in spans:
                p=funds.core.stats(x0,y0,l,h);r=funds.core.stats(y0,y0,l,h)
                rows.append(dict(cost=c,key=k,ref=ref,phase=ph,file=f,scaled=big,scale=scale,gap=gap,ok=int(abs(gap)<=.001),relative=p['relative'],ddDelta=p['dd']-r['dd'],calmarDelta=p['calmar']-r['calmar']))
            print(f,gap,flush=True)
    rowsave(out,'index.csv',rows);finish(out,dict(orders=False,forward=0,rows=len(rows)));print(verified(out))
if __name__=='__main__':validate(sys.argv[1])

