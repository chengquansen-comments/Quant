"""Paired audit of deletions, including candidates that failed return preservation."""
from .z8_jpl_native import *
from .z8_jyp_lock_extra_r1 import alt as past,exfolder
from .z8_jyp_lock_audit_r1 import panel5 as family5
from . import z2_robustness as gate0
summary=folder('review')
validated=['JPL37','JPL48','JPL49','JPL79','JPL87','JPL24','JPL62']
ablated=validated[:4]
dropped=lambda k:folder('drop-'+k.lower())
special=[home,H,G,Y,Q,N,U,*map(sid,validated),*map(dropped,ablated),Z0]
def size0(spec):
    cc,v,t,ch,h,vol,en=spec
    a,b={'J':(10,14),'simpleM':(8,11),'directM':(10,14),'dualM':(7,7),'dual':(7,7),'nonersi':(6,7),'five':(5,5),'relOnly':(6,6),'volOnly':(6,6)}[cc]
    gone={'full':[],'same':[5,7,20],'trim':[5,7,15]}.get(v)
    if gone is None:gone=[int(i)for i in next(r for r in data(SVD,'versions') if r['key']=='Z8.'+stages.get(v,'SV39-middle')+'@0.1.0')['removed'].split('|')]
    vs=sum(bool(set(ids)-set(gone))for ids in booklet['V'].values())
    # 195 score, cooling, sparse; JX credit and contraction; refund; profit; fill, growth, V7, repair; entry.
    c,d0={'full':(11,23),'noWood':(10,20),'noV':(9,19),'direct':(7,17),'credit':(6,13),
          'cash':(4,7),'profit':(5,8),'fire':(5,11),'spark':(5,10),'winner':(5,9),
          'simple':(3,4),'four':(2,3),'lever':(2,3),'park':(1,2),'parkBoost':(1,2)}[t]
    groups=[a,vs,c+en,3+int(vol)+int(ch)]
    signals=[b,25-len(gone),d0+en,5+int(vol)+2*int(ch)]
    return dict(structures=sum(groups),signals=sum(signals),sgroups='|'.join(map(str,groups)),ssignals='|'.join(map(str,signals)),half=int(sum(groups)<=20 and sum(signals)<=35),sectorRemoved='|'.join(map(str,gone)))
def at(k,c,s):
    if k==base:return read5(c,k,s)
    if s=='normal':return load0(k,c)
    if s=='native'and not plans[k][-1]:return dict(np.load(U/f'{c}-{k}.npz'))
    return dict(np.load(sid(k)/f'{s}-{c}.npz'))
def full(x,y):
    a=funds.core.stats(x,y,0,1300);b=funds.core.stats(y,y,0,1300)
    return a['cagr']>=b['cagr']-1e-10 and a['dd']<=b['dd']+1e-10
def perf(x,y,l,h):
    a=funds.core.stats(x,y,l,h)
    b=x['book'][l:h];q=y['book'][l:h]
    p=money(x)[l:h];r=money(y)[l:h];orders=x['order'][l:h]
    num=(p-r).sum(0)
    steady=np.prod(1.+p[:,:2].sum(1)/size)
    assert abs((b[:,0]-q[:,0]).sum()-num.sum())<1.e-5
    pre=x['decision'][l:h,2];lim=x['limits'][l:h,4]
    close,over=pressure28(x,*guard.scenes[-1][1:])
    a.update(gross=b[:,8].mean()/size,thirdUsed=b[:,5].mean()/size,reserve=b[:,4].mean()/size,
      turn=b[:,10].sum()*365.25/(funds.core.days[h]-funds.core.days[l]),cash=b[:,0].sum(),cashDelta=num.sum(),crypto=num[0],v7=num[1],third=num[2],
      credit=b[:,16].sum(),fees=b[:,[14,16,17]].sum(),fund=b[:,15].sum(),reserveCash=steady,thirdVsCash=a['multiple']/steady-1,
      requests=int(orders[:,:,8].sum()),filled=orders[:,:,1].sum()/max(1.e-9,orders[:,:,0].sum()),
      stale=x['inv'][l:h,4].mean(),partial=orders[:,:,10].sum(),vDays=sum(b[:,12]>1e-10),thirdDays=sum(b[:,13]>1e-10),
      cutHits=sum(pre>=1),cutMax=max(pre),authHits=sum(lim>=1.),authMax=max(lim),closeHits=sum(close[l:h]>=1.),closeMax=max(close[l:h]),upperHits=sum(over[l:h]>=1.))
    return a
def generate():
    locks={p.name:verified(p)for p in special}
    note=dict(locks=locks,base=official.ID,compare=validated,withdraw=ablated,selection='低成本和压力成本中较低的Calmar。按双成本年化、日历回撤和形态约束逐一核对。结构独立组、信号功能项，共同保留上游不加分。相同经济路径合票，给出去重和含旧族PBO。共同窗口首尾对齐及分子段、13段归因和撤回、年度、504期后滚动。',diagnostic='多轮事后观察。未预设邻域记不足。原生无首开保护版本使用独立修正，不改变原有上游。')
    seal(summary,'review',plans,note)
    rows={}
    def add(t,**values):rows.setdefault(t,[]).append(values)
    inventory={k:size0(p)for k,p in plans.items()}
    assert len(plans)==89 and size0(('J','full','full',1,12,1,1))['structures']==40
    index={};comp={};matrix={};navs={};clock=phase34['mix21'][:-1]
    for c in cost:
        history=family5(c)
        for j in past:
            f=exfolder(j);verified(f)
            for row in data(f,'index'):
                if row['case']=='normal'and row['cost']==c:history[row['key']]=np.load(f/row['file'])['nav']
        nms=[base,*plans];y=read5(c,base)
        for k in nms:
            x=at(k,c,'normal');history[k]=x['nav']
            for ph,l,h in spans:
                a=perf(x,y,l,h)
                comp[k,c,ph]=a
                add('metrics',key=k,cost=c,case='normal',phase=ph,**a)
            u=edge(x,y)
            for r in range(4):add('cycle',key=k,cost=c,phase=r,count=sum(clock==r),log=u[clock==r].sum())
            if k==base:continue
            for year in sorted(set(t[:4]for t in d34[1:])):
                ok=np.array([t[:4]==year for t in d34[1:]])
                add('years',key=k,cost=c,year=year,relative=np.expm1(u[ok].sum()),remaining=np.expm1(u[~ok].sum()))
            for l,h in old.blocks:add('events',key=k,cost=c,start=l,end=h,day=d34[l],last=d34[h],log=u[l:h].sum())
        for s in [*tests,'native']:
            y=at(base,c,s)
            for k in [base,*validated]:
                x=at(k,c,s)
                if s=='native':
                    v=x['nav'];p=x['cal']
                    add('native',key=k,cost=c,relative=v[-1]/y['nav'][-1]-1,total=v[-1]/size-1,dd=max(1-p/np.maximum.accumulate(p)))
                    continue
                for ph,l,h in spans:add('metrics',key=k,cost=c,case=s,phase=ph,**perf(x,y,l,h))
        names=list(history);navs[c]=history
        matrix[c]=np.column_stack([np.diff(v)/v[:-1]for v in history.values()])
        for k in plans:
            n=names.index(k);x=history[k];b=history[base]
            gains=np.diff(np.log(x/b));events={str(l):gains[l:h].sum()for l,h in old.blocks}
            p=sorted([max(v,0.)for v in events.values()],reverse=True)
            rates={}
            for ph,l,h in spans:
                for width,tail in product([126,252],[False,True]):
                    w=gate0.windows(d34[l:h+1],x[l:h+1],b[l:h+1],width,tail)
                    if ph=='all':rates[str(width)+('T' if tail else 'H')]=w['wins']/w['count']
                    add('windows',key=k,cost=c,phase=ph,width=width,tail=int(tail),wins=w['wins'],count=w['count'],joint=sum(j['joint']for j in w['rows']),remainder=w['remainder'],gate=w['status'])
            add('robust',key=k,cost=c,**rates,**gate0.concentration(events),**gate0.dsr(matrix[c],n,len(names)),ex1=np.expm1(gains.sum()-sum(p[:1])),ex3=np.expm1(gains.sum()-sum(p[:3])))
        print(c,'audited',len(history),flush=True)
    def uniq(pool):
        seen=[]
        for i in pool:
            if not any(all(np.allclose(matrix[c][:,i],matrix[c][:,j],atol=1.e-11,rtol=1.e-10)for c in cost)for j in seen):seen.append(i)
        return seen
    family=[names.index(x)for x in [base,*plans]]
    for tag,cols in [('new',family),('newUnique',uniq(family)),('all',list(range(len(names)))),('unique',uniq(range(len(names))))]:
        for n in [6,8]:
            result=gate0.audit.pbo({c:matrix[c][:,cols]for c in cost},n,[names[i]for i in cols])
            add('pbo',family=tag,n=len(cols),blocks=n,pbo=result['pbo'],ties=sum(t['rank_fraction']==.5 for t in result['splits']),names=' '.join(names[i]for i in cols))
    for k,p in plans.items():
        a=inventory[k];b=comp[base,'main','all']
        both=all(comp[k,c,'all']['cagr']>=comp[base,c,'all']['cagr']-1.e-10 and comp[k,c,'all']['dd']<=comp[base,c,'all']['dd']+1.e-10 for c in cost)
        safe=all(comp[k,c,'all']['authHits']==comp[k,c,'all']['closeHits']==0 for c in cost)
        add('screen',key=k,version=pid(k),**a,spec='|'.join(map(str,p)),main=comp[k,'main','all']['cagr'],stress=comp[k,'stress','all']['cagr'],ddMain=comp[k,'main','all']['dd'],ddStress=comp[k,'stress','all']['dd'],preserve=int(both),ordersSafe=int(safe),joint=int(both and a['half'] and safe))
    for group,eligible in [('all',list(plans)),('strict',[k for k in plans if inventory[k]['half']]),*[(k,[k])for k in validated]]:
        ret={c:[]for c in cost}
        for i in range(504,1300,126):
            h=min(i+126,1300)
            k=max(eligible,key=lambda k:min(gate0.engine.nav_stats(navs[c][k][:i],d34[:i])['calmar']for c in cost))
            add('choices',group=group,cut=d34[i-1],first=d34[i],last=d34[h],selected=k)
            for c in cost:ret[c].extend(matrix[c][i:h,names.index(k)])
        for c in cost:
            v=np.r_[1.,np.cumprod(1.+np.array(ret[c]))];y=navs[c][base][504:]
            a,b=[gate0.engine.nav_stats(v0,d34[504:])for v0 in [v,y]]
            add('walk',group=group,cost=c,relative=v[-1]*y[0]/y[-1]-1,calmar=a['calmar'],reference=b['calmar'],dd=a['drawdown'],ddRef=b['drawdown'])
    for name,r in rows.items():rowsave(summary,name+'.csv',r)
    finish(summary,dict(orders=False,qualified=[],forward=0));print(verified(summary))
if __name__=='__main__':generate()

