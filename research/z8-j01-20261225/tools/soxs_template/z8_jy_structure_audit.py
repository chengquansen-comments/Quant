"""JY06-12. Test the capital cycle and the economic role of each sleeve."""
from .z8_jy_structure_phase_r1 import *
from .z8_jy_proof import money
from .z8_wx35_decision import holm,signprob
from .z8_wx25_state import A25
def stepdiff(x,y):return np.diff(np.log(x['nav']/y['nav']))
def measures(x,b,l,h):
    z=funds.core.stats(x,b,l,h);a=x['book'][l:h];t=x['trace'][l:h];q=x['peak'][l:h];u=x['capital'][l:h]
    rr=np.diff(b['nav'][l:h+1])/b['nav'][l:h]
    ratio=a[:,8].mean()/b['book'][l:h,8].mean()
    matched=np.expm1(np.log(z['multiple'])-np.log1p(rr*ratio).sum())
    return dict(**z,matched=matched,gross=a[:,8].mean()/size,turn=a[:,10].sum(),fee=a[:,14].sum(),fund=a[:,15].sum(),resize=a[:,16].sum(),fee3=a[:,17].sum(),old=x['inv'][l:h,4].mean()/size,peak=q[:,2].max(),newFirst=q[:,3].max(),over=sum(q[:,3]>1),reserve=t[:,0].mean(),passive=(u[:,6]-u[:,8]).mean(),returned=u[:,8].mean(),used=a[:,5].mean()/size,crypto=a[:,6].mean()/size,v7=a[:,7].mean()/size,prior=t[:,1].mean(),confirmed=t[:,15].sum(),cash=a[:,0].sum(),cashDiff=a[:,0].sum()-b['book'][l:h,0].sum())
def run():
    for f in [G,GS,GC,F]:assert (f/'results.json').exists(),f
    GA.mkdir(exist_ok=True)
    p=read_json(G/'protocol.json')
    p.update(strategy_id='Z8.JY06-12-audit',data_visibility=dict(parent={f.name:verified(f)for f in [G,GS,GC,F,A25]},script=digest(Path(__file__))))
    p['variants'].update(read_json(F/'protocol.json')['variants'])
    p['parameters'].update(test='事后归因。净对数收益按当时已知状态拆分，前后各自63期首端非重叠窗口，先平均双成本、四阶段方向分开单侧检验，转弱负其余正并Holm校正。按双核同步强弱及各自63期累计对数收益除平方和根的正负分层。所有阶段以决策日而非结算日计。候选等敞口按组合净收益比例缩放，只作诊断。双核与第三仓归因保留实际周转、调拨费用。首尾窗口分别列示。')
    freeze(GA,p);print('sealed',flush=True)
    m=phases();ds=m['dates'].tolist();clock=m['mix21'][:-1];a=np.load(A25/'state.npz')
    np.testing.assert_array_equal(a['dates'],m['dates'])
    power=a['v63'][:-1,:2,5];alignment=2*(m['crypto21'][:-1]<2).astype(int)+(m['semi21'][:-1]<2)
    force=2*(power[:,0]>0).astype(int)+(power[:,1]>0);force[:63]=-1
    metrics=[];values=[];water=[];schedules=[];events=[];tests=[];check=[];years=[];folds=[];bench={};windows=[];keys=allplans+keys12;decomp=[];extra=[];ret={}
    for t in data(GC,'paths'):assert digest(G/t['file'])==t['parent']
    for c in cost:
        for base in ['J01','JV04']:
            b=read6(c,'J01',base);pure=read6(c,'JY06',base)
            rr=stepdiff(b,pure)
            if base=='J01':bench[c]=rr
            for k in (allplans if base=='J01'else mainkeys):
                x=read6(c,k,base)
                if k in mainkeys:cashbook=dict(np.load(GC/f'{base}-{k}-{c}.npz'))
                for ph,l,h in spans:
                    tag=dict(cost=c,base=base,key=k,phase=ph)
                    metrics.append(dict(**tag,case='normal',**measures(x,b,l,h)))
                    if k not in mainkeys:continue
                    delta=money(x)-money(pure)
                    net=stepdiff(x,pure);trade=stepdiff(x,cashbook);allocation=stepdiff(cashbook,pure)
                    np.testing.assert_allclose(net,trade+allocation,atol=1.e-10)
                    loc=np.arange(l,h)
                    for family,state,states in [('all',np.zeros(1300),[0]),('mix21',clock,range(4)),('align',alignment,range(4)),('energy',force,range(4)),('mix5',m['mix5'][:-1],range(4)),('mix42',m['mix42'][:-1],range(4))]:
                        for i in states:
                            mask=state[l:h]==i;ids0=loc[mask]
                            if len(ids0)==0:continue
                            v=delta[ids0].sum(0);cap=x['capital'][ids0]
                            decomp.append(dict(**tag,group=family,state=i,n=len(ids0),episodes=sum(mask&~np.r_[False,mask[:-1]]),trade=trade[ids0].sum(),allocation=allocation[ids0].sum(),net=net[ids0].sum(),relative=np.expm1(net[ids0].sum()),crypto=v[0],v7=v[1],third=v[2],cash=v.sum(),reserve=x['trace'][ids0,0].mean(),available=(cap[:,6]-cap[:,8]).mean(),use=x['book'][ids0,5].mean()/size))
                    g=stepdiff(x,b)
                    for i in range(4):
                        ix=loc[clock[loc]==i]
                        if not len(ix):continue
                        def adds(t):
                            return np.maximum(t['book'][ix,6:8]/size-t['capital'][ix,9:11],0).sum(0)
                        v=adds(x)-adds(b)
                        water.append(dict(**tag,stage=i,n=len(ix),free=(b['book'][ix,4]-x['book'][ix,4]).mean(),used3=(x['book'][ix,5]-b['book'][ix,5]).mean(),coreChange=(x['book'][ix,6:8]-b['book'][ix,6:8]).sum()/len(ix),net=g[ix].sum(),newC=v[0],newV=v[1],outside=g[l:h].sum()-g[ix].sum()))
        for row in data(GS,'paths')+data(F,'paths'):
            if row['cost']!=c:continue
            k=row['key'];s=row['case'];base=row.get('base','J01')
            z=F if k in keys12 else GS
            x=dict(np.load(z/row['file']));b=read6(c,'J01',base)if s=='normal'else dict(np.load(GS/f'{s}-J01-{c}.npz'))
            for ph,l,h in spans:
                tag=dict(cost=c,base=base,key=k,phase=ph,case=s)
                metrics.append(dict(**tag,**measures(x,b,l,h)))
                if k in keys12:
                    kind,t0,h0=k.split('-');ids0=m['mix'+h0][l:h]==int(t0)
                    g=stepdiff(x,b)[l:h];z0=(money(x)[l:h]-money(b)[l:h]).sum(0)
                    extra.append(dict(**tag,inside=g[ids0].sum(),outside=g[~ids0].sum(),net=g.sum(),crypto=z0[0],v7=z0[1],third=z0[2]))
        series={k:(read6(c,k)['nav'] if k in allplans else np.load(F/f'J01-normal-{k}-{c}.npz')['nav'])for k in keys}
        ref=series['J01'];ret[c]=np.column_stack([np.diff(series[k])/series[k][:-1]for k in keys])
        for j,k in enumerate(keys):
            v=series[k]
            for ph,l,h in spans:
                for n,t in product([126,252],[False,True]):
                    u=rb.windows(ds[l:h+1],v[l:h+1],ref[l:h+1],n,t)
                    windows.append(dict(key=k,cost=c,phase=ph,n=n,tail=int(t),wins=u['wins'],count=u['count'],status=u['status']))
            diff=np.diff(np.log(v/ref));g={str(l):diff[l:h].sum()for l,h in old.blocks}
            for l,h in old.blocks:events.append(dict(cost=c,key=k,start=ds[l],end=ds[h],log=g[str(l)]))
            for yr in sorted(set(x[:4]for x in ds[1:])):
                use=np.array([x[:4]==yr for x in ds[1:]])
                years.append(dict(cost=c,key=k,year=yr,relative=np.expm1(diff[use].sum()),omit=np.expm1(diff[~use].sum())))
            pos=sorted([max(0,x)for x in g.values()],reverse=True)
            check.append(dict(cost=c,key=k,**rb.dsr(ret[c],j,len(keys)),**rb.concentration(g),ex1=np.expm1(diff.sum()-sum(pos[:1])),ex3=np.expm1(diff.sum()-sum(pos[:3]))))
        for t in range(504,1300,126):
            h=min(t+126,1300)
            for k in keys:folds.append(dict(cost=c,cut=ds[t],end=ds[h],key=k,relative=(series[k][h]/series[k][t])/(ref[h]/ref[t])-1))
    for i in range(4):
        x=np.mean(list(bench.values()),axis=0)*(clock==i)
        b=np.asarray([x[t:t+63].sum()for _,l,h in spans[1:]for t in range(l,h-62,63)])
        b=b[abs(b)>1.e-10]*(-1 if i==2 else 1);n=len(b);w=int(sum(b>0))
        tests.append(dict(stage=i,n=n,w=w,p=signprob(n,w)))
    holm(tests)
    pbo=[]
    for n in [6,8]:
        for m0 in [len(allplans),len(keys)]:
            v=rb.audit.pbo({c:ret[c][:,:m0]for c in cost},n,keys[:m0])
            pbo.append(dict(n=n,family=m0,pbo=v['pbo']))
    for k,r in [('metrics',metrics),('decomposition',decomp),('cycle',water),('spillover',extra),('check',check),('pbo',pbo),('years',years),('events',events),('windows',windows),('sign',tests),('folds',folds)]:rowsave(GA,k+'.csv',r)
    finish(GA,dict(orders=False,forward=0,qualified=[]));print(verified(GA))
if __name__=='__main__':run()
