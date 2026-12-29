"""Review separate objectives, family selection uncertainty and joint stress."""
from .z8_jy_recombine_test import *
from .z8_jy_proof import money,edge
from .z8_wx38_report import sel
from .z8_jy_recombine_native import nativekeys
from .z8_wx35_decision import signprob,holm
K=loc28('check-r1')
refs28=dict(JY28='JY16',JY28D='JY16D',JY29='JY16D',JY29S='JY28D',JY29H='JY29',JY30='CW',JY31='JY16',JY31D='JY16D',JY32='JY16',JY32D='JY16D')
def comp28(c,k,s='normal'):
    if s=='normal':return read28(c,k)
    f=Z if s=='single'else S2 if s in ['exOil','half3']else S3
    return dict(np.load(f/f'{s}-{c}-{k}.npz'))
def pressure28(a,sh,drop,mm):
    c=a['core'];q=a['book'][:,5]/size
    normal=guard.pressures(c,q,sh,drop,mm)
    goal=a['goal'];old0=np.vstack([goal[0],c[:-1]])
    envelope=guard.stack(old0,goal)*np.sign(-guard.g.SEVERE)
    turn=guard.pressures(envelope,a['prior']+a['third'],sh,drop,mm)
    return normal,turn
def components(b):
    # Retain daily approved core quantities and transfers and put only the third trading flow in cash.
    net=money(b);np.testing.assert_allclose(net.sum(1),b['book'][:,0],atol=1.e-7)
    core=np.log1p(net[:,:2].sum(1)/size)
    return core,np.diff(np.log(b['nav']))-core
def run():
    boards=[P,S3,S2,L28,Z,M28]
    start(K,'audit-r1',dict(sources={p.name:verified(p)for p in boards},method='水看可比任务及时减仓、未退出和第三仓预留。木和火分别看双核心合成指数修复、扩张期的增量，5/21、21/63和42/126周期以及63期势能另列。土看水下负担、恢复和回撤次数，金看最差5%期及压力缺口。收盘实际模拟名义按分档保证金计，旧新叠加按各工具双向保守绝对额，第三仓用上期已持加本次目标作保守上界，可能重复计同向。现金对照按固定审批量与原费逐期剥离第三仓交易，不假设额外再投。按相同成本分别比较。全族29项另加8条年龄拆分与邻域。非重叠首尾126/252、按年和阶段扣差，时间扩展只对固定配置逐段比较和记录入选，不冒充跨版本连续组合。原生仅94期。'))
    ds=np.load(study/'clock.npz')['dates'].tolist();m=dict(np.load(study/'clock.npz'));px=m['price']
    strength=px[:2,63:]-px[:2,:-63]
    energy=np.r_[np.full(63,-1),2*(strength[0]>0)+(strength[1]>0)][:1300]
    tabs={v:[]for v in ['metrics','stress','additional','attribution','roles','stages','windows','robust','annual','events','pbo','splits','folds','selection','age','interaction','native']}
    def add(tab,**r):tabs[tab].append(r)
    ret={};library={};stresses={};paired={}
    keys=list(cfg28)
    for c in cost:
        b={k:read28(c,k)for k in keys}
        for q in data(Z,'index'):
            if q['cost']==c and q['case']!='single':b[q['key']+'-'+q['case']]=dict(np.load(Z/q['file']))
        names=list(b);ref=b['J01']
        library[c]=b
        ret[c]=np.column_stack([np.diff(x['nav'])/x['nav'][:-1]for x in b.values()])
        def metrics(x,y,k,s,ph,l,h):
            v=x['book'][l:h];q=y['book'][l:h]
            r=funds.core.stats(x,y,l,h)
            charges=v[:,14]+v[:,16]+v[:,17];g=v[:,8].mean()/size
            cm=np.diff(y['nav'][l:h+1])/y['nav'][l:h]
            matched=np.expm1(np.log(r['multiple'])-np.log1p(cm*g/(q[:,8].mean()/size)).sum())
            add('metrics',cost=c,key=k,case=s,phase=ph,**r,matched=matched,cash=v[:,0].sum(),cashDelta=v[:,0].sum()-q[:,0].sum(),cr=v[:,6].mean()/size,v7=v[:,7].mean()/size,third=v[:,5].mean()/size,reserve=v[:,4].mean()/size,gross=g,annualTurn=v[:,10].sum()*365.25/(funds.core.days[h]-funds.core.days[l]),fees=charges.sum(),fund=v[:,15].sum(),resize=v[:,16].sum(),old=x['inv'][l:h,4].mean()/size if 'inv' in x else '',close=v[:,22].max(),newFirst=x['peak'][l:h,3].max(),changed=x['trigger'][l:h].sum())
        def risk(x,y,k,s):
            for scenario,sh,drop,mm in guard.scenes:
                x0=pressure28(x,sh,drop,mm);b0=pressure28(y,sh,drop,mm)
                for clock,v,e in zip(['close','overlap'],x0,b0):
                    hit=v>=1;before=e>=1;tag=dict(key=k,cost=c,case=s,test=scenario,clock=clock)
                    add('stress',**tag,peak=max(v),day=ds[1+int(np.argmax(v))],n85=sum(v>.85),n100=sum(hit),added=sum(hit&~before),removed=sum(before&~hit),higher=sum(hit&(v>e+1.e-10)))
                    for i in np.flatnonzero(hit&~before):add('additional',**tag,decision=ds[i],end=ds[i+1],candidate=v[i],baseline=e[i])
        for k,x in b.items():
            for ph,l,h in spans:metrics(x,ref,k,'normal',ph,l,h)
            risk(x,ref,k,'normal')
        for s in ['delay','single','stuck','half','half3','exOil']:
            y=comp28(c,'J01',s)
            for k in keyset:
                x=comp28(c,k,s)
                for ph,l,h in spans:metrics(x,y,k,s,ph,l,h)
                risk(x,y,k,s)
        controls=list(refs28.items())+[(k,'J01')for k in keyset if k!='J01']+[('JY31','JY30'),('JY31','size16'),('JY31D','JY31'),('JY31D','CW'),('JY31D','X109'),('JY29','X138'),('JY28','S31'),('JY29S','JY29'),('CW','sizeOnly'),('JY32','JY31'),('JY32D','JY31D')]
        b['size16D']=dict(np.load(M28/f'{c}-JY31D-none.npz'));controls.append(('JY31D','size16D'))
        for k,r0 in list(dict.fromkeys(controls)):
            x=b[k];y=b[r0];net=edge(x,y);dx=money(x)-money(y);u,v=components(x);r,t=components(y)
            asset=x['assets']
            for ph,l,h in spans:
                tag=dict(cost=c,key=k,ref=r0,phase=ph)
                q=dx[l:h].sum(0);effect=net[l:h].sum();mv=x['book'][l:h]-y['book'][l:h]
                assert abs(effect-sum(u[l:h]-r[l:h])-sum(v[l:h]-t[l:h]))<1e-8
                add('attribution',**tag,relative=np.expm1(effect),cash=q.sum(),crypto=q[0],v7=q[1],third=q[2],coreLog=sum(u[l:h]-r[l:h]),thirdLog=sum(v[l:h]-t[l:h]),reserve=mv[:,4].mean(),used=mv[:,5].mean(),fee=mv[:,16].sum(),fund=mv[:,15].sum())
                def trade(z):return z['order'][l:h,1:,0],z['flow'][l:h,1:,0]
                qq,ff=trade(x);q0,f0=trade(y);wt=np.minimum(qq,q0)
                timely=lambda a,b:(np.divide(a,b,out=np.zeros_like(a),where=b>1e-9)*wt).sum()/max(wt.sum(),1.e-9)
                p0=funds.core.stats(x,y,l,h);p1=funds.core.stats(y,y,l,h)
                z=m['mix21'][l:h]
                add('roles',**tag,water=timely(ff,qq)-timely(f0,q0),task=wt.sum(),old=(y['inv'][l:h,4]-x['inv'][l:h,4]).mean(),wood=net[l:h][z==0].sum(),fire=net[l:h][z==1].sum(),earth=p1['ulcer']-p0['ulcer'],metal=p1['es']-p0['es'],give=net[l:h][z==2].sum(),shrink=net[l:h][z==3].sum(),dd=p1['dd']-p0['dd'],n15=p1['n15']-p0['n15'])
                for n,phase in [('fast',m['mix5']),('middle',m['mix21']),('slow',m['mix42']),('energy',energy)]:
                    for i in range(4):
                        mask=phase[l:h]==i
                        add('stages',**tag,method=n,state=i,n=mask.sum(),log=net[l:h][mask].sum())
                if 'ages'in x:
                    ages0=x['ages'][l:h]
                    add('age',**tag,cDays=sum(ages0[:,2]>0),vDays=sum(ages0[:,3]>0),both=sum((ages0[:,2]>0)&(ages0[:,3]>0)),cutC=ages0[:,2].mean(),cutV=ages0[:,3].mean())
        for k,r0,t0,scale in [('JY31','JY16','CW','size16'),('JY31D','JY16D','CW','size16D'),('JY28','JY16','S31','S12'),('JY29','JY16D','X138','X109')]:
            for ph,l,h in spans:
                change=lambda a,v:edge(b[a],b[v])[l:h].sum()
                base='J01'if k.startswith('JY31')else scale
                net=change(k,r0)-change(t0,base)
                add('interaction',cost=c,key=k,phase=ph,ref=r0,other=t0,anchor=base,log=net,increment=np.expm1(net),vsRef=np.expm1(change(k,r0)))
        for i,k in enumerate(names):
            x=b[k];v=x['nav']
            for r0 in ['J01']+([refs28[k]]if k in refs28 else []):
                y=b[r0];delta=edge(x,y);tag=dict(cost=c,key=k,ref=r0)
                w={}
                for ph,l,h in spans:
                    for n,tail in product([126,252],[False,True]):
                        q=rb.windows(ds[l:h+1],v[l:h+1],y['nav'][l:h+1],n,tail)
                        if ph=='all':w[str(n)+('T'if tail else 'H')]=q['wins']/q['count']
                        add('windows',**tag,phase=ph,width=n,tail=int(tail),count=q['count'],wins=q['wins'],status=q['status'])
                for yr in sorted(set(z[:4]for z in ds[1:])):
                    use=np.array([z[:4]==yr for z in ds[1:]])
                    add('annual',**tag,year=yr,gain=np.expm1(delta[use].sum()),omit=np.expm1(delta[~use].sum()))
                g={str(l):delta[l:h].sum()for l,h in old.blocks};pos=sorted([max(0,z)for z in g.values()],reverse=True)
                for l,h in old.blocks:add('events',**tag,start=ds[l],end=ds[h],log=g[str(l)])
                add('robust',**tag,**w,**rb.dsr(ret[c],i,len(names)),**rb.concentration(g),ex1=np.expm1(delta.sum()-sum(pos[:1])),ex3=np.expm1(delta.sum()-sum(pos[:3])))
        for k in nativekeys:
            x=dict(np.load(L28/f'{c}-{k}.npz'));y=dict(np.load(L28/f'{c}-J01.npz'))
            a=x['raw'].sum(0)-y['raw'].sum(0)
            add('native',cost=c,key=k,total=x['nav'][-1]/size-1,relative=x['nav'][-1]/y['nav'][-1]-1,dd=max(1-x['cal']/np.maximum.accumulate(x['cal'])),crypto=a[0],v7=a[1],third=a[2],cash=sum(a),triggers=x['trig'].sum())
        print(c,len(names),flush=True)
    for n in [6,8]:
        for h in [len(keys),len(names)]:
            v=rb.audit.pbo({c:y[:,:h]for c,y in ret.items()},n,names[:h]);add('pbo',blocks=n,n=h,pbo=v['pbo'])
            for q in v['splits']:add('splits',blocks=n,n=h,**q)
    for i in range(504,1300,126):
        h=min(1300,i+126)
        scores={k:min(funds.core.stats(library[c][k],library[c]['J01'],0,i-1)['calmar']for c in cost)for k in keys}
        win=max(scores,key=scores.get)
        for k in keys:
            row=dict(key=k,start=ds[i],end=ds[h],trainEnd=ds[i-1],score=scores[k],chosen=int(k==win))
            for c in cost:row[c]=np.expm1(edge(library[c][k],library[c]['J01'])[i:h].sum())
            add('selection',**row)
    for n,rows in tabs.items():
        if rows:rowsave(K,n+'.csv',rows)
    finish(K,dict(n=len(names),orders=False,forward=0,qualified=[]));print(verified(K))
if __name__=='__main__':run()
