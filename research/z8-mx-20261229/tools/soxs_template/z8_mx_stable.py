"""Post hoc test of the stronger post-HYPE two-sleeve substitution. No promotion."""
from .z8_mx_phase import *
from .z8_mx_audit import stressrow
from . import z8_mx_challenge as test
W=HOME/'09-mx06'
def extra06(c):
    boot()
    rows=[];week=[];matched=[]
    key='06'
    for b in ('R','B'):
        matched.append(m.d.locally(test.exposure,Y=W)(c,key,b))
        for selected in maskset(key,b):
            assert min(selected)>0
            plan=[key]*1300
            for i in selected:
                l,h=blocks[i];plan[l-CUT:h-CUT]=[b]*(h-l)
            x=join(switched(c,plan),early(c,key));r=joint(c,b)
            store(W/(c+'-'+b+'-'+'-'.join(map(str,selected))+'.npz'),**x)
            week.append(dict(cost=c,ref=b,mask=selected,n=len(selected),relative=x['nav'][-1]/r['nav'][-1]-1,
                             cm=metric(x)['calmar'],refcm=metric(r)['calmar']))
    for scene in ('normal',*cases):
        z=load(latefile(c,key)) if scene=='normal'else post(c,key,scene)
        if scene!='normal':store(W/f'{scene}-{c}.npz',**z)
        for b in ('R','B'):rows.append(dict(cost=c,ref=b,scenario=scene,**stressrow(z,anchored(c,b,scene),scene)))
        print(c,scene,flush=True)
    for n,arr in [('withdraw',week),('stress',rows),('matched',matched)]:tab(W/f'{c}-{n}.csv',arr)
def start06():
    checkcodes(BANDS)
    seal(W,'additional',dict(reason='看到分段表现后追加验证。06保留R原加密，换半导体和第三仓。原有编号，不加入新试验计票。',
        tests='全窗等均名义重新成交、最大和前三正段切回、原执行段六场景，原有反证及门槛不变。',mask={b:maskset('06',b) for b in ('R','B')}),[P,Q,BANDS])
    with ProcessPoolExecutor(2)as pool:list(pool.map(extra06,COST))
    sealend(W,posthoc=True)
if __name__=='__main__':
    try:start06()
    except Exception as e:fail(W,e);raise
