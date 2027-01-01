"""Portfolio and within-repair attribution. Future phase labels are joined only after all paths are frozen."""
from .z8_muo_fit import *
from .z8_muo_withdraw import episode_windows
from datetime import date,timedelta
from collections import defaultdict
integrated=home/'13-merged'
def receipts2(x):
    p=x['receipt'];s=x['inventoryTest']
    amounts=np.zeros((1300,2))
    for i in range(1299):
        old=s[i,0]*s[i,1]/S;new=s[i+1,0]*s[i,1]/S
        n,first,approved,hold,add=p[i]
        amounts[i,0]=np.abs(rule.receipts(old,new,n,first,approved)).sum()
        amounts[i,1]=np.abs(rule.receipts(old,new,n+first,add-first,approved)).sum() if x['stage'][i,9]>1.e-10 else 0.
    assert np.max(amounts[:,1]-x['stage'][:,9])<1.e-8
    return amounts
def counts(v):return int(sum(abs(v)>1.e-10))
def run():
    if sealed(integrated):return
    assert sealed(metricsC)
    freeze(integrated,[fitC,metricsC,planC],dict(goal='拆解先试探、条件追加、平均强度的机械追加和扩张留存。申请、获批、净增、收益分列。按实际第二与第三次仍在修复的收盘做等时比较，不给已退出样本补信号。下一状态与是否从修复进入扩张只能在结算后归因。',execution='新增成交证据为相同方向的下一个收盘存量扣原申请、旧库存、首档后的正余量，并受本次获批数量限制。加密成交与半导体日结持仓代理分开理解。差分使用两个独立组合与相同成本，不能把目标额度当成成交金额。'))
    try:
        tab=defaultdict(list);data=table(metricsC,'metrics')
        panel,fix=signal();eps=episode_windows();assert len(eps)==28
        for md in modes:
            for c in costs:
                paths={k:book(c,k,md)for k in subjects}
                for k,ref in [(T,B),(M,T),(F,T),(F,M),(H,F),(K,H),(K,leadersC()[0]),(K,T),(F,G)]:
                    x,y=paths[k],paths[ref]
                    for ph in ['actual','dual','post','late','earlyClean','native94']:
                        l,r=phases[ph];find=lambda j:one(data,key=j,cost=c,mode=md,ref=B,phase=ph)
                        q,b=find(k),find(ref)
                        diff=lambda field:float(q[field])-float(b[field])
                        cash=(x['rows'][l:r,:3]-y['rows'][l:r,:3]).sum(0)*S
                        tab['pairs'].append(dict(key=k,ref=ref,cost=c,mode=md,phase=ph,dYear=diff('cagr'),dDD=diff('dd'),dCM=diff('calmar'),dSort=diff('sortino'),dGross=diff('gross'),turn=diff('turn'),relative=float(q['multiple'])/float(b['multiple'])-1.,crypto=cash[0],semi=cash[1],third=cash[2],cash=cash.sum(),preserved=diff('cagr')>=-.005 and diff('dd')<=.001 and float(q['calmar'])>=float(b['calmar'])*.995))
                for k in subjects:
                    x=paths[k]
                    for ph in ['actual','dual','post']:
                        l,h=phases[ph]
                        nav=x['nav'][l:h+1];cmdd=max(1.-nav/np.maximum.accumulate(nav))
                        cal=x['cal'][days[l]:days[h]+1];d=1.-cal/np.maximum.accumulate(cal)
                        j0=int(d.argmax());i0=int(cal[:j0+1].argmax())
                        day=lambda i:str(date.fromisoformat(dates[l])+timedelta(days=int(i)))
                        tab['peaks'].append(dict(key=k,mode=md,cost=c,phase=ph,commonDD=cmdd,calendarDD=max(d),start=day(i0),end=day(j0)))
                        if ph=='post':
                            for t in range(l,h):
                                if days[t+1]<=i0+days[l] or days[t]>=j0+days[l]:continue
                                base0=paths[B];x0=t-cut
                                tab['trough'].append(dict(key=k,cost=c,mode=md,decision=dates[t],close=dates[t+1],action=x['stage'][x0,10]if k in variants else 0.,goalGap=abs(x['goal'][x0]-base0['goal'][x0]).sum(),heldGap=abs(x['core'][x0]-base0['core'][x0]).sum(),maxPnlGap=max(abs(x['rows'][t,:3]-base0['rows'][t,:3]))*S,calendarDD=max(d)))
                    if k not in variants:continue
                    f=x['stage'];paid=receipts2(x);ref=paths[T]
                    assert np.max(abs(f[:,10]-np.abs(x['receipt'][:,4]).sum(1)))<1.e-8
                    credited=(f[:,9]>1.e-10)
                    assert not np.any(credited&(f[:,4]<=1.e-10))
                    for i in range(1300):
                        tab['actions'].append(dict(key=k,cost=c,mode=md,decision=dates[i+cut],nextDay=dates[i+cut+1],**dict(zip('phase start age ext efficiency energy volume score retained progress covered travel'.split(),panel[i])),confirmed=f[i,4],fresh=f[i,5],pilotRequested=f[i,6],addRequested=f[i,7],pilotAllowed=f[i,8],addAllowed=f[i,9],allowed=f[i,10],carryAnchor=f[i,11],carry=f[i,12],amountC=f[i,14],amountV=f[i,15],before=f[i,16],after=f[i,17],pilotReceipt=paid[i,0],addReceipt=paid[i,1],goalDelta=(abs(x['goal'][i])-abs(ref['goal'][i])).sum(),holdDelta=(abs(x['core'][i])-abs(ref['core'][i])).sum()))
                    ex=np.diff(np.log(x['nav'][cut:]/ref['nav'][cut:]));net=(x['rows'][cut:,:3]-ref['rows'][cut:,:3]).sum(1)*S
                    for idx,(i,j0) in enumerate(eps,1):
                        ok=int(j0<1300 and panel[j0,0]==1)
                        arm=credited[i:j0]
                        first=int(np.argmax(arm))if np.any(arm)else -1
                        tab['episodes'].append(dict(key=k,cost=c,mode=md,index=idx,begin=dates[cut+i],end=dates[cut+j0],periods=j0-i,post=int(i>=982),expand=ok,score=counts(panel[i:j0,7]),confirm=counts(f[i:j0,4]),approved=sum(arm),first=first+1 if first>=0 else 0,additional=f[i:j0,9].sum(),settled=paid[i:j0,1].sum(),lastConfirmed=f[j0-1,4],lastPilot=f[j0-1,8],lastSecond=f[j0-1,9],lastScore=panel[j0-1,7],netLog=sum(ex[i:j0]),net=sum(net[i:j0]),follow=sum(ex[j0:min(1300,j0+5)])))
                    for ph in ('actual','dual','post','late'):
                        l,h=phases[ph];sl=slice(l-cut,h-cut)
                        a=credited[sl];u=f[sl]
                        tag=dict(key=k,cost=c,mode=md,phase=ph)
                        tab['coverage'].append(dict(**tag,pilot=counts(u[:,8]),receipt=counts(paid[sl,0]),evidence=counts(u[:,4]),second=counts(u[:,9]),episodes=len(set(u[a,0])),extra=u[:,9].sum(),cashLimit=u[:,9].sum()*S,received=counts(paid[sl,1]),filledCount=len(set(u[paid[sl,1]>1.e-10,0])),receivedProxy=sum(paid[sl,1])*S,extension=counts(u[:,12]),amount=counts(u[:,10]),expansionEligible=counts(u[:,11])))
                        for n in (2,3):
                            subset=[(i,j)for i,j in eps if l-cut<=i<h-cut and j-i>=n]
                            for what in ('signal','second'):
                                for bit in (0,1):
                                    rows=[(i,j)for i,j in subset if int((panel[i+n-1,7] if what=='signal'else f[i+n-1,9])>1e-10)==bit]
                                    tab['landmark'].append(dict(**tag,step=n,filter=what,positive=bit,n=len(rows),expand=sum(j<1300 and panel[j,0]==1 for i,j in rows),nextLog=sum(ex[i+n-1]for i,j in rows)))
                        for status in ('all','expand','other','outside'):
                            select=np.zeros(1300,bool)
                            for i,j in eps:
                                if status=='all'or (status=='expand'and panel[j,0]==1)or (status=='other' and panel[j,0]!=1):select[i:j]=True
                            if status=='outside':select=panel[:,0]!=0
                            masked=select[sl]
                            tab['outcome'].append(dict(**tag,group=status,n=sum(masked),days=sum(a&masked),amount=sum(u[masked,9]),netLog=ex[sl][masked].sum(),cash=net[sl][masked].sum()))
        for key,rows in tab.items():csvout(integrated,key,rows)
        end(integrated,episodes=len(eps),matched=fix)
    except Exception:fail(integrated);raise
if __name__=='__main__':run()
