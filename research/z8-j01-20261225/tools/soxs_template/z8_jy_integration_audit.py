"""Five roles, ledger reconciliation and chronological falsification."""
from .z8_jy_integration_roles import *
from .z8_jy_integration_specific import X
from .z8_jy_integration_counter import near
from .z8_jy_proof import money,edge
from .z8_wx38_report import sel
bundles=[F,T,N,B,X]
def named(folder,n):return dict(np.load(folder/n))
def obs(x,b,l,h):
    t=x['trace'][l:h];q=x['book'][l:h];p=x['peak'][l:h]
    vals=money(x)[l:h];dd=money(b)[l:h]
    np.testing.assert_allclose(vals.sum(1),q[:,0],atol=1.e-6)
    d0=(vals-dd).sum(0)
    a=x['actions'][l:h]
    g=q[:,8].mean()/size
    r=np.diff(b['nav'][l:h+1])/b['nav'][l:h]
    z=funds.core.stats(x,b,l,h)
    return dict(**z,cash=vals.sum(),cashDelta=d0.sum(),C=d0[0],V=d0[1],T=d0[2],gross=g,matched=np.expm1(np.log(z['multiple'])-np.log1p(r*g*size/b['book'][l:h,8].mean()).sum()),turn=q[:,10].sum(),annualTurn=q[:,10].sum()*365.25/(funds.core.days[h]-funds.core.days[l]),fees=q[:,14].sum(),fund=q[:,15].sum(),transfer=q[:,16].sum(),fee3=q[:,17].sum(),old=x['inv'][l:h,4].mean()/size,peak=p[:,2].max(),newFirst=p[:,3].max(),breach=sum(p[:,3]>1.),reserve=q[:,4].mean()/size,idle=q[:,9].mean()/size,used=q[:,5].mean()/size,cr=q[:,6].mean()/size,semi=q[:,7].mean()/size,catch=x['trigger'][l:h].sum(),fire=sum(t[:,25]>1.e-10),credit=sum(t[:,17]>1.e-10),refund=sum(t[:,24]>1.e-10),denied=sum(t[:,26]>1.e-10),defer=sum(a[:,2]>1.e-10),water=sum(a[:,3]>1.e-10))
def run():
    A.mkdir(exist_ok=True);p=read_json(F/'protocol.json')
    p.update(strategy_id='Z8.JY13-audit',data_visibility=dict(source={f.name:verified(f)for f in bundles},code=digest(Path(__file__))))
    p['parameters'].update(details='19个主比较与近邻及5项拆除另核。撤回按原13阶段先按两成本较低贡献排序，表中额外给各成本独立账面扣除，分开报告。主年化按自然时间，回撤为日历，Calmar和窗口按共同收盘。JY15R对J01、X93及X93+C+V，JY15对J01、X109、JY13。近邻同时跑赢对应第三仓单项终值和Calmar记通过。交易分仓先校正调拨费用。')
    freeze(A,p);print('sealed',flush=True)
    ds=np.load(study/'clock.npz')['dates'].tolist()
    metrics=[];table=[];legs=[];wc=[];gates=[];event=[];years=[];ret={};alpha=[];state=[];flow=[];calendar=[]
    for c in cost:
        b={k:readp(c,k)for k in keys};j0=b['J01'];nav={k:a['nav']for k,a in b.items()}
        groups={k:named(B,f'cash-{c}-{k}.npz')for k in keys}
        def compare(k,x,case,ref,y,span=spans):
            for ph,l,h in span:
                q=funds.core.stats(x,y,l,h);r=funds.core.stats(y,y,l,h)
                table.append(dict(cost=c,key=k,case=case,ref=ref,phase=ph,**q,ddDiff=q['dd']-r['dd'],cmDiff=q['calmar']-r['calmar'],cashDiff=(x['book'][l:h,0]-y['book'][l:h,0]).sum()))
        for k,x in b.items():
            for ph,l,h in spans:metrics.append(dict(cost=c,key=k,phase=ph,case='normal',**obs(x,j0,l,h)))
            if k not in primary:continue
            third=grid[k][0];core=tag('J01',1,1)
            raw=tag(third,1,1)
            for ref in dict.fromkeys(['J01',third,core,raw,'X109','X93','JY13','JY14','JY15','JY15R']):
                if k==ref:continue
                y=b[ref];compare(k,x,'normal',ref,y)
                delta=money(x)-money(y);z=x['book']-y['book'];base=edge(groups[k],groups[ref]);net=edge(x,y)
                for ph,l,h in spans:
                    q=delta[l:h].sum(0)
                    flow.append(dict(cost=c,key=k,ref=ref,phase=ph,relative=np.expm1(net[l:h].sum()),C=q[0],V=q[1],T=q[2],cash=q.sum(),reserve=z[l:h,4].mean(),used=z[l:h,5].mean(),cr=z[l:h,6].mean(),semi=z[l:h,7].mean(),transfer=z[l:h,16].sum(),coreLog=base[l:h].sum(),tradeLog=(net-base)[l:h].sum()))
            for ph,l,h in spans:
                dif=lambda u,v:edge(b[u],b[v])[l:h].sum()
                w=dif(k,'J01');t=dif(third,'J01');cc=dif('C','J01');v=dif('V','J01')
                terms=np.array([cc,v,t,dif(core,'J01')-cc-v,dif(tag(third,1,0),'J01')-cc-t,dif(tag(third,0,1),'J01')-v-t])
                rest=dif(raw,'J01')-terms.sum();order=dif(k,raw)
                assert abs(w-terms.sum()-rest-order)<1.e-9
                alpha.append(dict(cost=c,key=k,phase=ph,third=third,crypto=cc,semi=v,sleeve=t,CV=terms[3],CT=terms[4],VT=terms[5],CVT=rest,coordination=order,interaction=np.expm1(w-cc-v-t),total=np.expm1(w)))
                for n in np.unique(j0['asset']):
                    use=j0['asset'][l:h]==n
                    state.append(dict(cost=c,key=k,phase=ph,asset=n,n=use.sum(),log=edge(x,j0)[l:h][use].sum()))
        for s in ['delay','single','half3','block3','half','stuck','thin','lagV']:
            sv={r['key']:named(T,r['file']) for r in data(T,'index')if r['case']==s and r['cost']==c}
            ref=sv.get('J01',j0)
            for k,x in sv.items():
                for ph,l,h in spans:metrics.append(dict(cost=c,key=k,phase=ph,case=s,**obs(x,ref,l,h)))
                if k in primary:
                    a=grid[k][0];compare(k,x,s,a,sv.get(a,b[a]))
        for path in [N,X]:
            for row in data(path,'index'):
                if row['cost']!=c:continue
                k=row['key'];case=row['case'];x=named(path,row['file'])
                if case=='dates':continue
                if case in near:nav[k+'-'+case]=x['nav']
                for ref in ['J01',grid[k][0]]:
                    compare(k,x,case,ref,b[ref],[('all',504,1300),('pre',504,982),('post',982,1300)]if case=='walk'else spans)
        for row in data(B,'index'):
            if row['cost']!=c or row['key']=='dates':continue
            x=named(B,row['file']);k=row['key'];nav['off-'+k]=x['nav'];z=b['JY15R'];delta=money(z)-money(x)
            for ph,l,h in spans:
                q=delta[l:h].sum(0)
                legs.append(dict(cost=c,role=k,phase=ph,relative=np.expm1(edge(z,x)[l:h].sum()),C=q[0],V=q[1],T=q[2],cash=q.sum(),**{'without_'+t:v for t,v in funds.core.stats(x,j0,l,h).items()}))
        family=list(nav);ret[c]=np.column_stack([np.diff(nav[k])/nav[k][:-1]for k in family])
        for i,k in enumerate(family):
            if k not in keys:continue
            for ref in (['J01',grid[k][0]]if k in primary else ['J01']):
                a=nav[k];z=nav[ref];delta=np.diff(np.log(a/z))
                for ph,l,h in spans:
                    for width,tail in product([126,252],[False,True]):
                        win=rb.windows(ds[l:h+1],a[l:h+1],z[l:h+1],width,tail)
                        wc.append(dict(cost=c,key=k,ref=ref,phase=ph,width=width,tail=int(tail),wins=win['wins'],n=win['count'],status=win['status']))
                g={str(l):delta[l:h].sum()for l,h in old.blocks}
                for l,h in old.blocks:event.append(dict(cost=c,key=k,ref=ref,start=ds[l],end=ds[h],log=g[str(l)]))
                for year in sorted(set(t[:4]for t in ds[1:])):
                    mask=np.array([t[:4]==year for t in ds[1:]])
                    years.append(dict(cost=c,key=k,ref=ref,year=year,relative=np.expm1(delta[mask].sum()),ex=np.expm1(delta[~mask].sum())))
                pos=sorted([max(v,0.)for v in g.values()],reverse=True)
                gates.append(dict(cost=c,key=k,ref=ref,**rb.dsr(ret[c],i,len(family)),**rb.concentration(g),ex1=np.expm1(delta.sum()-sum(pos[:1])),ex3=np.expm1(delta.sum()-sum(pos[:3]))))
        if c==cost[0]:family0=family
        else:assert family==family0
        print(c,len(family),flush=True)
    pbo=[];splits=[]
    for n,w in product([len(keys),len(family)],[6,8]):
        v=rb.audit.pbo({c:r[:,:n]for c,r in ret.items()},w,family[:n])
        pbo.append(dict(family=n,width=w,pbo=v['pbo'],ties=sum(t['rank_fraction']==.5 for t in v['splits'])))
        for q in v['splits']:splits.append(dict(family=n,width=w,**q))
    for k,v in [('metrics',metrics),('comparisons',table),('attribution',flow),('interactions',alpha),('roles',legs),('windows',wc),('checks',gates),('blocks',event),('years',years),('pbo',pbo),('splits',splits),('issuer',state)]:rowsave(A,k+'.csv',v)
    finish(A,dict(family=family,orders=False,forward=0,qualified=[]));print(verified(A))
if __name__=='__main__':run()
