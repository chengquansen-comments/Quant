"""JY four-cell decomposition, chronology, concentration and family diagnostics."""
from .z8_jy_stress import *
from .z8_wx42_forecast import periods0
def readcase(c,k,s):
    if s=='normal':return loadp(c,k)
    return dict(np.load((T if s in modes else N)/f'{s}-{c}-{k}.npz'))
def money(x):
    b=x['book']
    return np.c_[b[:,1],b[:,2]-b[:,16],b[:,3]+b[:,16]]
def edge(x,y):
    return np.diff(np.log(x['nav']/y['nav']))
def run():
    U.mkdir(exist_ok=True)
    p=read_json(P/'protocol.json')
    p.update(strategy_id='Z8.JY-proof',data_visibility=dict(parent={n.name:verified(n)for n in [P,N,T,Z]},script=digest(Path(__file__))))
    p['parameters'].update(accounting='组合相对增量用终值比减一；相互作用为组合乘J01除以两单项再减一。固定执行净现金差和复合净对数分别计算。第三仓净交易剥离V7调拨费；资金预留、已回收与额外占用按实际模拟路径逐期统计。额外展开JY02对01、03对02。13块与年份撤销差额不伪作重放。邻域按两个成本相对同核心净增且Calmar提高计通过。')
    freeze(U,p);print('sealed',flush=True)
    dates=np.load(study/'clock.npz')['dates'].tolist()
    table=[];links=[];effects=[];flows=[];phases=[];audit=[];windows=[];segments=[];year=[];ret={};plans=list(sets)+[k+'-'+s for k in focal for s in neighbors]
    for c in cost:
        b={k:loadp(c,k)for k in sets}
        cc={k:dict(np.load(Z/f'{c}-{k}.npz'))for k in sets}
        for k in sets:
            np.testing.assert_allclose(money(b[k])[:,:2].sum(1),cc[k]['raw'].sum(1),atol=1.e-6)
        def score(k,x,j,s,ph,l,h):
            q=x['book'][l:h];t=x['trace'][l:h];pp=x['peak'][l:h];z=funds.core.stats(x,j,l,h)
            table.append(dict(cost=c,key=k,case=s,phase=ph,**z,cash=q[:,0].sum(),cashDelta=q[:,0].sum()-j['book'][l:h,0].sum(),gross=q[:,8].mean()/size,cr=q[:,6].mean()/size,v=q[:,7].mean()/size,third=q[:,5].mean()/size,reserve=q[:,4].mean()/size,turn=q[:,10].sum(),fees=q[:,14].sum(),fund=q[:,15].sum(),transfer=q[:,16].sum(),fee3=q[:,17].sum(),old=x['inv'][l:h,4].mean()/size,peak=pp[:,2].max(),newFirst=pp[:,3].max(),breach=sum(pp[:,3]>1),returning=sum(t[:,5]),added=sum(t[:,8]>1.e-10)))
        for s in modes:
            group=b if s=='normal'else {k:readcase(c,k,s)for k in (sets if s=='delay'else focusKeys)}
            for ph,l,h in spans:
                for k,x in group.items():score(k,x,group['J01'],s,ph,l,h)
                for k,(a,t)in pairs0.items():
                    if k not in group:continue
                    x,y,z,j=[group[v]for v in [k,a,t,'J01']]
                    gain=lambda x,y:edge(x,y)[l:h].sum()
                    cash=lambda x,y:(money(x)-money(y))[l:h].sum(0)
                    g=gain(x,y)-gain(z,j);f=cash(x,y)-cash(z,j)
                    effects.append(dict(cost=c,case=s,phase=ph,key=k,core=a,third=t,vsJ=np.expm1(gain(x,j)),vsCore=np.expm1(gain(x,y)),vsThird=np.expm1(gain(x,z)),interaction=np.expm1(g),log=g,cashInteraction=f.sum(),ci=f[0],vi=f[1],ti=f[2]))
        for k in focal:
            for s in [*neighbors,'common','drop1','drop3','walk']:
                x=readcase(c,k,s);a=b[pairs0[k][0]]
                if s in neighbors:b[k+'-'+s]=x
                for ph,l,h in (periods0 if s=='walk'else spans):
                    score(k,x,b['J01'],s,ph,l,h)
                    q=funds.core.stats(x,a,l,h);r=funds.core.stats(a,a,l,h)
                    links.append(dict(cost=c,key=k,case=s,phase=ph,vsCore=q['relative'],calmarDiff=q['calmar']-r['calmar'],ddDiff=q['dd']-r['dd'],cash=(x['book'][l:h,0]-a['book'][l:h,0]).sum()))
        for k,a in [(k,v[0])for k,v in pairs0.items()]+[('X40','J01'),('X38','J01'),('JY02','JY01'),('JY03','JY02'),('JY04','JY02'),('JY05','JY04')]:
            x=b[k];y=b[a];dx=money(x)-money(y);dz=x['book']-y['book'];tt=x['trace']-y['trace']
            net=edge(x,y);budget=edge(cc[k],cc[a])
            for ph,l,h in spans:
                tag=dict(cost=c,key=k,ref=a,phase=ph)
                j=dx[l:h].sum(0);u=dz[l:h];q=tt[l:h];m=net[l:h];g=budget[l:h]
                flows.append(dict(**tag,relative=np.expm1(m.sum()),cash=j.sum(),crypto=j[0],v7=j[1],third=j[2],coreLog=g.sum(),thirdLog=m.sum()-g.sum(),released=-u[:,4].mean(),used3=u[:,5].mean(),cr=u[:,6].mean(),v=u[:,7].mean(),idle=u[:,9].mean(),transfer=u[:,16].sum(),fee3=u[:,17].sum(),fund=u[:,15].sum(),less=sum(u[:,4]<-1.e-6),more=sum(u[:,4]>1.e-6),confirmed=q[:,15].sum()))
                for name,mask in [('less',u[:,4]<-1e-6),('more',u[:,4]>1e-6),('same',abs(u[:,4])<=1e-6)]:
                    f=dx[l:h][mask].sum(0)
                    phases.append(dict(**tag,mode=name,n=sum(mask),released=-u[mask,4].sum(),net=m[mask].sum(),crypto=f[0],v7=f[1],third=f[2]))
        ret[c]=np.column_stack([np.diff(b[k]['nav'])/b[k]['nav'][:-1] for k in plans])
        for j,k in enumerate(plans):
            x=b[k];g0=rb.dsr(ret[c],j,len(plans))
            for ref in ['J01']+([pairs0[k][0],pairs0[k][1]]if k in pairs0 else []):
                y=b[ref];net=edge(x,y);w={}
                for ph,l,h in spans:
                    for n,tail in product([126,252],[False,True]):
                        t=rb.windows(dates[l:h+1],x['nav'][l:h+1],y['nav'][l:h+1],n,tail)
                        for r in t['rows']:windows.append(dict(cost=c,key=k,ref=ref,phase=ph,n=n,tail=int(tail),**r))
                        if ph=='all':w[str(n)+('T'if tail else 'H')]=t['wins']/t['count']
                g={str(l):net[l:h].sum()for l,h in old.blocks}
                for l,h in old.blocks:segments.append(dict(cost=c,key=k,ref=ref,start=dates[l],end=dates[h],log=g[str(l)]))
                for yr in sorted(set(v[:4]for v in dates[1:])):
                    use=np.array([v[:4]==yr for v in dates[1:]])
                    year.append(dict(cost=c,key=k,ref=ref,year=yr,relative=np.expm1(net[use].sum()),ex=np.expm1(net[~use].sum())))
                pos=sorted([max(0,v)for v in g.values()],reverse=True)
                audit.append(dict(cost=c,key=k,ref=ref,**w,**g0,**rb.concentration(g),ex1=np.expm1(sum(g.values())-sum(pos[:1])),ex3=np.expm1(sum(g.values())-sum(pos[:3]))))
        print(c,flush=True)
    prob=[];parts=[]
    for n in [6,8]:
        q=rb.audit.pbo(ret,n,plans);prob.append(dict(n=n,pbo=q['pbo'],ties=sum(r['rank_fraction']==.5 for r in q['splits'])))
        for v in q['splits']:parts.append(dict(n=n,**v))
    for n,rows in [('metrics',table),('effects',effects),('flows',flows),('release',phases),('sensitivity',links),('check',audit),('windows',windows),('blocks',segments),('years',year),('pbo',prob),('splits',parts)]:rowsave(U,n+'.csv',rows)
    finish(U,dict(forward=0,orders=False,qualified=[]));print(verified(U))
if __name__=='__main__':run()
