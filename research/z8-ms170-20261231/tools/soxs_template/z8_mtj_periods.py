"""Round 3. Window anchor and phase sensitivity."""
from .z8_mtj_fit import *
def parentkey(k):return '129E'
focuskeys=[*trialsJ,*controls]
def pairpaths(c,k,kind):
    if k in arms:return (regular(c,k),full(c,'E'),1.075,1.075)if kind=='raw'else(regular(c,k,fitdir),ref_path(c,k),*scales(c,k))
    if k=='140A'and kind=='risk':return source(c,k,kind),load(lastFit.fitdir/(c+'-'+k+'-standard.npz')),*lastFit.scales(c,k)
    if k in CAND and kind=='risk':
        return source(c,k,kind),full(c,'E'),float(only(table(hist.fit,'results-'+c),key=k,ref='E',phase='full')['scale']),1.075
    return source(c,k),full(c,'E'),1.075,1.075
def exposures(t,c,k,kind,x,y,s,s0):
    series=kind
    for ph,(l,r)in segments.items():
        parts=[('event',[(dates[i],slice(max(i,l),min(j,r)))for i,j in breaks if i<r and j>l]),('fixed',[(dates[i],slice(i,min(i+63,r)))for i in range(max(l,cut),r,63)])]
        diff=np.diff(np.log(x['nav']/y['nav']));diff[abs(diff)<1.e-12]=0.
        for name,regions in parts:
            ch={q:float(diff[j].sum())for q,j in regions}
            pos=sorted([v for v in ch.values() if v>0],reverse=True);sumlog=float(diff[l:r].sum())
            t['events'].append(dict(key=k,cost=c,series=series,phase=ph,source=name,**rb.concentration(ch),remove1=np.expm1(sumlog-sum(pos[:1])),remove3=np.expm1(sumlog-sum(pos[:3])),unassigned=sumlog-sum(ch.values())))
            if ph=='full':
                for tag,j in regions:
                    sumleg=(x['rows'][j,:3]-y['rows'][j,:3]).sum(0)*S
                    t['parts'].append(dict(key=k,cost=c,series=series,source=name,date=tag,crypto=sumleg[0],semi=sumleg[1],third=sumleg[2],log=ch[tag],relative=np.expm1(ch[tag]),removed=np.expm1(sumlog-ch[tag])))
        if ph in ('full','pre','post','late','actual'):
            for w in (126,252):
                for tail in (0,1):
                    check0=rb.windows(dates[l:r+1],x['nav'][l:r+1],y['nav'][l:r+1],w,bool(tail))
                    t['windows'].append(dict(cost=c,key=k,series=series,phase=ph,width=w,tail=tail,wins=check0['wins'],count=check0['count'],joint=sum(int(v['joint'])for v in check0['rows']),status=check0['status'],remainder=check0['remainder']))
        if k in arms:
            bb=full(c,parentkey(k));top=full(c,'124E')
            if series=='risk':
                bb=load(hist.fit/f'{c}-{parentkey(k)}-E.npz');top=load(hist.fit/f'{c}-124E-E.npz')
            # "parent" relative for paired historical paths; official risk targets can differ.
            cash=(x['rows'][l:r,:3]-bb['rows'][l:r,:3]).sum(0)*S
            flat=lambda v:np.prod(1+v['rows'][l:r,:2].sum(1))
            delta=lambda v:(x['nav'][r]/x['nav'][l])/(v['nav'][r]/v['nav'][l])-1.
            entry=x['permission'][max(0,l-cut):r-cut];cnt=len(entry);cutq=entry[:,25:32]
            t['profile'].append(dict(key=k,cost=c,series=series,phase=ph,days=cnt,lower=sum(cutq.sum(1)>1.e-10),material=sum(cutq.sum(1)*S>=1),amount=cutq.sum()*S,totalAdded=entry[:,11:18].sum()*S,crypto=cash[0],semi=cash[1],third=cash[2],net=sum(cash),flat=flat(x)/flat(bb)-1,vsParent=delta(bb),vs124=delta(top),meanGross=x['rows'][l:r,3].mean(),scale=s,refScale=s0))
    for i,day in enumerate(dates):
        t['nav'].append(dict(key=k,cost=c,series=kind,day=day,i=i,nav=x['nav'][i],ref=y['nav'][i]))
    for i,v in enumerate(x['cal']):
        t['calendar'].append(dict(key=k,cost=c,series=kind,day=str(np.datetime64(dates[0])+np.timedelta64(i,'D')),i=i,nav=v))
    if k in arms:
        for yr in sorted(set(q[:4]for q in dates[1:])):
            index=np.array([d[:4]==yr for d in dates[1:]])
            t['year'].append(dict(key=k,cost=c,series=kind,year=yr,relative=np.expm1(sum(diff[index])),removed=np.expm1(sum(diff[~index]))))

def shift(t,c,k,kind,x,y,b):
    for ph in ['full','pre','post','late']:
        l,r=segments[ph]
        for w in [126,252]:
            for i in range(min(w,r-l-w+1)):
                info=rb.windows(dates[l+i:r+1],x['nav'][l+i:r+1],y['nav'][l+i:r+1],w,False)
                t['offsets'].append(dict(cost=c,key=k,series=kind,ref=b,phase=ph,width=w,offset=i,wins=info['wins'],count=info['count'],rate=info['wins']/info['count'],enough=int(info['count']>=4)))
def run():
    if check(periods):return
    assert check(fitdir)
    freeze(periods,'146',[plan,rawdir,fitdir],dict(focus=lead(),scope='原倍率与配平后跨首尾、全起点、HYPE分段及逐年分解。每个起点内部按共同日收益不重叠，起点之间不能视为独立。'))
    try:
        t=defaultdict(list)
        for c in costs:
            for k in focuskeys:
                for series in (['raw']if k in ['E','39S','JLR96']else ['raw','risk']):
                    x,y,s,b=pairpaths(c,k,series)
                    t['metrics'].extend(compare_metrics(c,k,'E',x,y,series))
                    exposures(t,c,k,series,x,y,s,b)
                    if k in arms:
                        t['nominal'].append(dict(cost=c,key=k,series=series,**oldb.a.matched(x,y,0,N)))
                        for q in ['129E','134C','124E','140A']:
                            base=source(c,q,series)
                            t['compare'].extend(compare_metrics(c,k,q,x,base,series))
                    if k==lead():
                        shift(t,c,k,series,x,y,'E')
                        shift(t,c,k,series,x,source(c,'129E',series),'129E')
        for ref,series,ph,w in product(['E','129E'],['raw','risk'],['full','pre','post','late'],[126,252]):
            part=pick(t['offsets'],ref=ref,series=series,phase=ph,width=w,enough=1)
            a0,b0=[pick(part,cost=c) for c in costs]
            assert len(a0)==len(b0)
            acceptable=sum(min(i['rate'],j['rate'])>=.6 for i,j in zip(a0,b0))
            t['anchors'].append(dict(ref=ref,series=series,phase=ph,width=w,valid=len(a0),both=acceptable,fraction=acceptable/len(a0)if a0 else None))
        for name,values in t.items():save(periods,name,values)
        end(periods,'按原首尾门槛验收，遍历起点只作敏感性。入篮后完整126和252期分别至多两窗与一窗。',selected=lead())
    except Exception as err:failed(periods,err);raise
if __name__=='__main__':run()
