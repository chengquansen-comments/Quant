"""JY23–27. Paired value, amount, distribution and validation; no trading."""
from .z8_jy_absorb_learn import *
from .z8_jy_stability import bootci,signprob,holm
U=jy('audit-r1')
def parts(x):
    if 'raw'in x:return x['raw']
    return money(x)
def metrics23(x,j0,a,l,h,short=False):
    v=x['nav'];r=np.diff(v[l:h+1])/v[l:h];r0=np.diff(j0['nav'][l:h+1])/j0['nav'][l:h];r1=np.diff(a['nav'][l:h+1])/a['nav'][l:h]
    ratios=x['receipt'][l:h];net=parts(x)[l:h];ledger=net-parts(a)[l:h]
    np.testing.assert_allclose(r,net.sum(1)/size,atol=1.e-9)
    assert np.min(ratios[:,2]-ratios[:,3:5].sum(1))>=-1.e-9
    if not short:
        t=funds.core.stats(x,j0,l,h);b=x['book'][l:h];peak=x['peak'][l:h]
        gross=b[:,8].mean()/size
        control=lambda u,ref:np.expm1(np.log(t['multiple'])-np.log1p(u*gross/(ref['book'][l:h,8].mean()/size)).sum())
        t.update(annualTurn=b[:,10].sum()*365.25/(funds.core.days[h]-funds.core.days[l]),fee=b[:,14].sum(),fund=b[:,15].sum(),adj=b[:,16].sum(),thirdfee=b[:,17].sum(),reserve=b[:,4].mean()/size,gross=gross,old=x['inv'][l:h,4].mean()/size,peak=peak[:,2].max(),newFirst=peak[:,3].max(),breach=sum(peak[:,3]>1.),matchJ=control(r0,j0),matchParent=control(r1,a))
    else:
        q=x['cal'];dd=1-q/np.maximum.accumulate(q)
        t=dict(relative=v[-1]/j0['nav'][-1]-1,dd=dd.max(),multiple=v[-1]/v[0],capture=r[r0>0].sum()/r0[r0>0].sum(),worst=r.min(),reserve=x['t'][:,0].mean())
    credit=ratios[:,3:5].sum(1)
    return dict(**t,parent=v[h]/v[l]/(a['nav'][h]/a['nav'][l])-1,cash=net.sum(),vsJ=net.sum()-parts(j0)[l:h].sum(),vsParent=ledger.sum(),c=ledger[:,0].sum(),v=ledger[:,1].sum(),t=ledger[:,2].sum(),
       water=ratios[:,2].mean()*size,acceptedC=ratios[:,3].mean()*size,acceptedV=ratios[:,4].mean()*size,left=ratios[:,5].mean()*size,n=sum(credit>1.e-9))
def run():
    folders=[G,H,N,SX,W]
    seals={f.name:verified(f)for f in folders}
    U.mkdir(exist_ok=True);p=read_json(G/'protocol.json')
    p.update(strategy_id='Z8.JY23-27-audit',strategy_version='0.1.1',data_visibility=dict(source=seals,script=digest(Path(__file__))))
    p['parameters'].update(analysis='归因以两条完整反事实路径的三仓净变化为单位，包含库存、再平衡与资金反馈。各自主案另比较同预留现金。把累计对数差与现金差按两种放行次序平均，双成本先在同日配对，再按两个时期独立划分不重叠94期。检验各核心贡献是否偏正以及V7是否较高，六项做Holm校正。每段63期循环块抽4000次。阶段用当期已知状态；净损益归在结算对应的信号期。滚动先验冻结，非独立前瞻。')
    freeze(U,p);print('sealed',flush=True)
    m=clock23();ds=m['dates'].tolist();rng=np.random.default_rng(2425)
    tables={n:[]for n in ['long','native','gates','events','windows','calendar','learning','arms','regimes','ledger','ci','sign','pbo','folds','recovery']}
    def put(table_name,**q):tables[table_name].append(q)
    ret0={};weights={};plans=[(k,s)for k in parents for s in modesAll]
    for c in cost:
        j0=real(c,'J01');ret0[c]=[]
        for k in parents:
            book={s:load23(c,k,s)for s in modesAll}
            full=book['all'];cash0=book['cash'];paths=modes23[:4]
            for s,x in book.items():
                v=x['nav'];ret0[c].append(np.diff(v)/v[:-1])
                for ph,l,h in slices:
                    z=metrics23(x,j0,full,l,h)
                    if ph=='last':z['disp']=None
                    put('long',key=k,mode=s,case='normal',cost=c,period=ph,**z)
                if s in modes23:
                    sh=named(W,f'cash-{c}-{k}-{s}.npz');b0=named(W,f'cash-{c}-{k}-cash.npz')
                    v0=x['book']-cash0['book']
                    for ph,l,h in slices:
                        q=v0[l:h];a=x['receipt'][l:h]
                        true=parts(x)[l:h]-parts(cash0)[l:h]
                        i0=ret(x)[l:h]-ret(cash0)[l:h]
                        d0=ret(sh)[l:h]-ret(b0)[l:h]
                        put('ledger',cost=c,key=k,period=ph,mode=s,release=-q[:,4].mean(),grossC=q[:,6].mean(),grossV=q[:,7].mean(),grossT=q[:,5].mean(),pledgedC=a[:,3].mean()*size,pledgedV=a[:,4].mean()*size,coreLog=d0.sum(),tradeLog=i0.sum()-d0.sum(),relative=val(i0),cash=true.sum(),crypto=true[:,0].sum(),v7=true[:,1].sum(),third=true[:,2].sum())
                for ref,y in [('J01',j0),('all',full)]:
                    if s=='all'and ref=='all':continue
                    z=ret(x)-ret(y);con={str(l):z[l:h].sum()for l,h in old.blocks}
                    pos=sorted([max(vv,0)for vv in con.values()],reverse=True)
                    tag=dict(key=k,cost=c,mode=s,ref=ref)
                    for l,h in old.blocks:put('events',**tag,start=ds[l],end=ds[h],log=z[l:h].sum())
                    for yr in sorted(set(vv[:4]for vv in ds[1:])):
                        use=np.array([t[:4]==yr for t in ds[1:]])
                        put('calendar',**tag,year=yr,relative=val(z[use]),omit=val(z[~use]))
                    for ph,l,h in spans:
                        for n,t in product([126,252],[False,True]):
                            w=rb.windows(ds[l:h+1],v[l:h+1],y['nav'][l:h+1],n,t)
                            put('windows',**tag,period=ph,n=n,tail=int(t),wins=w['wins'],count=w['count'],status=w['status'])
                    put('gates',**tag,**rb.concentration(con),ex1=np.expm1(z.sum()-sum(pos[:1])),ex3=np.expm1(z.sum()-sum(pos[:3])))
            for case in ['native','single']:
                bn=readshort(c,'J01',case)
                a={s:named(N,f'{c}-{k}-{s}-{case}.npz')for s in (modesAll if case=='native'else modes23)}
                for s,x in a.items():
                    put('native',cost=c,key=k,mode=s,case=case,**metrics23(x,bn,a['all'],0,94,True))
                q=arms([ret(a[s])for s in paths]);q0=arms([parts(a[s]).sum(1)for s in paths])
                put('arms',key=k,cost=c,period=case,cLog=q[:,0].sum(),vLog=q[:,1].sum(),cCash=q0[:,0].sum(),vCash=q0[:,1].sum(),total=val(q.sum(1)),n=94)
            q=arms([ret(book[s])for s in paths]);q0=arms([parts(book[s]).sum(1)for s in paths])
            np.testing.assert_allclose(q.sum(1),ret(full)-ret(cash0),atol=1.e-10)
            weights[c,k]=q
            for ph,l,h in slices:
                jx=q[l:h];z=q0[l:h]
                put('arms',key=k,cost=c,period=ph,cLog=jx[:,0].sum(),vLog=jx[:,1].sum(),cCash=z[:,0].sum(),vCash=z[:,1].sum(),total=val(jx.sum(1)),n=h-l)
                stages=[('mix'+str(w),m['mix'+str(w)])for w in (5,21,42)]
                for name,t in stages:
                    for i in range(4):
                        ix=t[l:h]==i;layer=jx[ix]
                        if ix.any():put('regimes',key=k,cost=c,period=ph,clock=name,stage=i,n=ix.sum(),episodes=sum(ix&~np.r_[False,ix[:-1]]),cLog=layer[:,0].sum(),vLog=layer[:,1].sum(),net=val(layer.sum(1)),cCash=z[ix,0].sum(),vCash=z[ix,1].sum())
            for s in ['expanding','last','rank']:
                x=named(W,f'{c}-{k}-{s}.npz')
                for ph,l,h in [('all',504,1300),('pre',504,982),('post',982,1300)]:
                    put('learning',key=k,cost=c,mode=s,period=ph,**metrics23(x,j0,full,l,h))
            for case in ['single','trulyNoBNO','half','half3','stuck','block3']:
                a=readlong(c,k,case);j0s=readlong(c,'J01',case)
                for s in (modes23 if case in ['single','trulyNoBNO']else mainm[2:]):
                    x=named(H if case in ['single','trulyNoBNO']else SX,f'{case}-{c}-{k}-{s}.npz')
                    for ph,l,h in spans:put('long',key=k,cost=c,case=case,period=ph,mode=s,**metrics23(x,j0s,a,l,h))
        ret0[c]=np.column_stack(ret0[c]+[np.diff(j0['nav'])/j0['nav'][:-1]])
        print(c,flush=True)
    ids=[k+'-'+s for k,s in plans]+['J01']
    for n in [6,8]:
        q=rb.audit.pbo(ret0,n,ids)
        put('pbo',n=n,trials=len(ids),pbo=q['pbo'])
        for r in q['splits']:put('folds',n=n,**r)
    for r in tables['gates']:r.update(rb.dsr(ret0[r['cost']],plans.index((r['key'],r['mode'])),len(ids)))
    for k in parents:
        q=np.mean([weights[c,k]for c in cost],axis=0)
        for n,z in [('crypto',q[:,0]),('semi',q[:,1]),('spread',q[:,1]-q[:,0])]:
            b=np.array([z[i:i+94].sum()for _,l,h in spans[1:]for i in range(l,h-93,94)]);b=b[abs(b)>1.e-10];m0=len(b);wins=int(sum(b>0))
            put('sign',key=k,leg=n,wins=wins,count=m0,p=signprob(m0,wins))
            for ph,l,h in spans:
                lo,hi=bootci(z[l:h],np.ones(h-l,bool),h-l,rng,63)
                put('ci',key=k,leg=n,period=ph,lo=lo,hi=hi)
    holm(tables['sign'])
    for n,v in tables.items():
        if v:rowsave(U,n+'.csv',v)
    finish(U,dict(orders=False,forward=0,qualified=[]));print(verified(U))
if __name__=='__main__':run()
