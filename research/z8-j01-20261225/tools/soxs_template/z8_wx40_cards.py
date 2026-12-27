"""WX41. Cross-cycle mandates, net attribution and event removal with re-execution."""
from .z8_wx40_value_r2 import *
from .z8_wx38_effects import measure,stack,dif,names,rate
subset=[0,1,2,4,5,8,16,20,21,31]
def p41():
    p=read_json(A/'protocol.json')
    p.update(strategy_id='Z8.WX41-cards',strategy_version='1.0.0',variants={label(k):p['variants'][label(k)]for k in subset}|{f'Z8.WX41-{label(k)}-{n}@1.0.0':[k,n]for k,n in product([0,4],['best1','best3','best3block','cycle3'])},
      data_visibility=dict(source={u.name:verified(u)for u in [A,B,X,U,V,study]},script=digest(Path(__file__))),
      scoring='无综合评分。按同底座、同段两成本水木火土金各项增量、独立能力、敞口匹配、实际付出、完整组合分别列示。五项以正为好，不用一个项目替另一个项目达标。')
    p['parameters'].update(research='相对J01和针对模块的参照，主责在5、21、42三个周期和两段两成本方向须分别核验，土金另看等名义。水按同日同币同任务配平，按换仓任务固定指令单列。风险预算不相加。保留原32组族证据。每段按21个共同决策期分组，首端起算。正负与剔除前三分别核算，组内相依，不视作样本外。',
        challenge='WX40事后反证。对J和F各取原单D25日净差两成本较低值排行，固定撤销最大一天、三天和前三个不重叠21期整块，撤销当期该底座全部换仓让价，重新跑库存、预留、费用和三仓。周期择时同法限第504期后有效日，撤回三天，不重训。扣除和重跑分列。公布日期与强度，不以日期或币种制定豁免。')
    return p
def run():
    Y.mkdir(exist_ok=True);freeze(Y,p41());print('sealed',flush=True)
    m=dict(np.load(study/'clock.npz'));ds=m['dates'].tolist();tab=[];summary=[];event=[];coins=[];rank=[];rr=[]
    for c in cost:
        q=stack([read(c,k)for k in subset],ds)
        comparisons=[(0,k)for k in subset]+[(4,5),(4,20),(5,21),(20,21),(2,0),(1,5)]
        for ph,l,h in spans:
            for band in [5,21,42]:
                a=measure(q,m,l,h,band)
                for ref,k in comparisons:
                    i,j=subset.index(ref),subset.index(k);z=dif(q,a,i,j,l,h)
                    x0,x1=rate(q,[i,j],l,h)
                    tab.append(duty.clean(dict(cost=c,phase=ph,band=band,base=label(ref),key=label(k),water0=x0,water1=x1,**z)))
            for k in subset:
                i=subset.index(k);ret=np.diff(np.log(q['nav'][i,l:h+1]/q['nav'][0,l:h+1]))
                tag=dict(cost=c,phase=ph,key=label(k))
                groups=[]
                for t in range(l,h,21):
                    end=min(h,t+21);val=ret[t-l:end-l].sum();groups.append(val)
                    event.append(dict(**tag,start=ds[t],end=ds[end],log=val))
                z=np.array(groups);p=np.maximum(z,0);s=p.sum()
                summary.append(dict(**tag,n=len(z),plus=sum(z>1.e-10),minus=sum(z< -1.e-10),pos=s,neg=z.sum()-s,
                    top3=sum(sorted(p)[-3:])/s if s else '',ex3=np.expm1(z.sum()-sum(sorted(p)[-3:])),ex1=np.expm1(z.sum()-max(p)),effective=s*s/(p@p)if s else ''))
    orders=data(U,'orders');daily=data(U,'daily');sig=data(V,'signals')
    for c,k,step in product(cost,anchors,[25,100]):
        t=[u for u in orders if u['cost']==c and u['base']==label(k)and u['step']==str(step)]
        for ph,l,h in spans:
            for coin in ['ALL']+list(quote.coins[:4]):
                z=[v for v in t if l<=int(v['i'])<h and (coin=='ALL'or v['coin']==coin)]
                if not z:continue
                vals={f:sum(float(r[f])for r in z)for f in ['price','extra','funding','net','request','before','after']}
                coins.append(dict(base=label(k),cost=c,step=step,phase=ph,coin=coin,orders=len(z),**vals))
    print('cards',flush=True);d.boot(d.state())
    for k in [0,4]:
        sh={c:np.array([float(u['net'])for u in daily if u['cost']==c and u['base']==label(k) and u['step']=='25'])for c in cost}
        cycle=np.array([float(r['cycle'])>0 for r in sig if r['base']==label(k)])
        val=np.minimum(sh['main'],sh['stress'])
        for action in ['best1','best3','best3block','cycle3']:
            iscycle=action=='cycle3';start=504 if iscycle else 0
            on=cycle.copy()if iscycle else np.ones(1300,bool)
            groups=[np.arange(i,min(i+21,1300))for i in range(0,1300,21)]if action=='best3block'else [np.array([i])for i in np.flatnonzero(on)]
            omit=sorted(groups,key=lambda g:-val[g].sum())[:1 if action=='best1'else 3]
            assert min(val[g].sum()for g in omit)>0
            for g in omit:
                rank.append(dict(base=label(k),test=action,first=ds[g[0]],last=ds[g[-1]],main=sh['main'][g].sum(),stress=sh['stress'][g].sum()))
            keep=on.copy();keep[np.concatenate(omit)]=False
            for c in cost:
                ref=read(c,k);_,x=getbook(c,k+1,keep.astype(int)*25)
                v=dict(np.load(V/f'{label(k)}-{c}-normal-cycle.npz'))if iscycle else read(c,k+1)
                store(Y/f'{c}-{k}-{action}.npz',nav=x['nav'],cal=x['cal'],book=x['book'],enabled=keep)
                for ph,l,h in spans:
                    l=max(l,start)
                    rr.append(dict(base=label(k),test=action,cost=c,phase=ph,original=funds.core.stats(v,ref,l,h)['relative'],
                      shadow=sh[c][l:h][keep[l:h]].sum(),**funds.core.stats(x,ref,l,h)))
            print(label(k),action,flush=True)
    for s,v in [('roles',tab),('events',summary),('blocks',event),('assets',coins),('omit',rank),('replay',rr)]:rowsave(Y,s+'.csv',v)
    finish(Y,dict(forward=0,orders=False,paths=16));print(verified(Y))
if __name__=='__main__':run()
