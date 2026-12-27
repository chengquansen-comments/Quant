"""Post-table 2x2: halt additional fire, return uncommitted cash, or both."""
from .z8_jy_integration_specific import *
D=root('allocation')
def rerun(c,k,mode):
    src=inspect.getsource(play)
    if mode=='cash':src=src.replace('if idx>=0 and credit+v>1.e-10:', 'if False:')
    if mode=='cool':src=src.replace('            if v>1.e-10:', '            if False:')
    env=dict(globals());exec(compile(src,'<priority switch>','exec'),env)
    return env['play'](c,k)
def run():
    stage(D,'allocation',dict(source=verified(A),extra='看到主表后的机制归因，保持原模块，分别只退额外被动预留、只停超过漂移的新增火，并与两者皆开、皆关比较。仅对额外协调的逐段增量，按两成本配对，分前后段各自21和63期循环块4000次，双成本对数差均值的95%区间。分原双核共同周期和63期各自势能方向。追加消融只解释，不参与选择。',variants={k+'-'+s:'Z8.'+k+'-'+s+'@0.1.0'for k in focus2 for s in ['cash','cool']}))
    boot();tab=[];block=[];ci=[];phase=[];rng=np.random.default_rng(15093)
    m=dict(np.load(study/'clock.npz'));ds=m['dates'];strength=m['price'][:2,63:]-m['price'][:2,:-63]
    energy=np.r_[np.full(63,-1),2*(strength[0]>0)+(strength[1]>0)][:1300]
    for k in focus2:
        base=tag(grid[k][0],1,1);deltas=[]
        for c in cost:
            q=dict(raw=readp(c,base),joint=readp(c,k))
            for mode in ['cash','cool']:
                q[mode]=rerun(c,k,mode)
                store(D/f'{c}-{k}-{mode}.npz',**q[mode]);print(c,k,mode,flush=True)
            delta={n:np.diff(np.log(x['nav']/q['raw']['nav']))for n,x in q.items()}
            v=delta['joint'];deltas.append(v)
            for l,h in old.blocks:block.append(dict(cost=c,key=k,start=ds[l],end=ds[h],log=v[l:h].sum()))
            for ph,l,h in spans:
                for n,x in q.items():
                    s=x['book']-q['raw']['book'];a=s[l:h]
                    tab.append(dict(cost=c,key=k,phase=ph,mode=n,relative=np.expm1(delta[n][l:h].sum()),cash=a[:,0].sum(),reserve=-a[:,4].mean(),c=a[:,1].sum(),v=(a[:,2]-a[:,16]).sum(),t=(a[:,3]+a[:,16]).sum(),interaction=np.expm1((v-delta['cash']-delta['cool'])[l:h].sum()),vsJ=x['nav'][h]/x['nav'][l]/(readp(c,'J01')['nav'][h]/readp(c,'J01')['nav'][l])-1))
                for clock,z in [('cycle',m['mix21']),('energy',energy)]:
                    for j0 in range(4):
                        i=np.flatnonzero(z[l:h]==j0)+l
                        phase.append(dict(cost=c,key=k,phase=ph,clock=clock,state=j0,n=len(i),log=v[i].sum()))
        x=np.mean(deltas,0)
        for width in [21,63]:
            draws=[]
            for ph,l,h in spans[1:]:
                n=h-l;ii=(rng.integers(n,size=(4000,(n+width-1)//width,1))+np.arange(width))%n
                draws.append(x[l:h][ii.reshape(4000,-1)[:,:n]].sum(1))
            a,b=np.expm1(np.quantile(sum(draws),[.025,.975]))
            ci.append(dict(key=k,width=width,lo=a,hi=b))
    for s,r in [('metrics',tab),('blocks',block),('ci',ci),('phases',phase)]:rowsave(D,s+'.csv',r)
    finish(D,dict(orders=False,forward=0));print(verified(D))
if __name__=='__main__':run()
