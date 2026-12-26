"""WX03. Objective vectors, phase splits, cross-mechanism costs and historical evidence."""
from .z8_wx02_cycle import *
from collections import defaultdict
failed=report
report=R/'z8-wx03-review-r2_20261226'
def ratio(x,y):return float(x/y)if abs(y)>1.e-10 else None
def worst(x):
    return -np.sort(x)[:int(np.ceil(.05*len(x)))].mean()
def risk(nav):
    below=1-nav/np.maximum.accumulate(nav)
    peaks=np.flatnonzero(below<1.e-13)
    depth=np.maximum.reduceat(below,peaks)
    return dict(dd=max(below),n5=sum(depth>.05),n10=sum(depth>.10),n15=sum(depth>.15),n20=sum(depth>.20),deep=sum(below>=.20),time15=sum(below>=.15),
       duration=max(np.diff(np.r_[peaks,len(nav)-1])),under=(below>1.e-10).mean(),ulcer=np.sqrt(np.mean(below**2)))
def basic(nav,cal,ref,yrs):
    r=np.diff(nav)/nav[:-1];rr=np.diff(ref)/ref[:-1]
    z=np.diff(np.log(nav));idx=np.arange(0,len(z)-62,63)
    quarter=np.array([z[i:i+63].sum()for i in idx]); total=nav[-1]/nav[0]
    m=risk(cal);a=total**(1/yrs)-1
    return dict(**m,cagr=a,multiple=total,relative=total/(ref[-1]/ref[0])-1,calmar=ratio(a,risk(nav)['dd']),
        sharpe=r.mean()/r.std(ddof=1)*np.sqrt(252),sortino=r.mean()/np.sqrt(np.mean(r.clip(max=0)**2))*np.sqrt(252),
        capture=ratio(r[rr>0].sum(),rr[rr>0].sum()),es=worst(r),worst=min(r),disp=quarter.std(ddof=1),q10=np.quantile(quarter,.1),neg=sum(quarter<0),blocks=len(idx))
def water(order,flow):
    out={}
    for k,sel in [('buy',[0]),('sell',[1]),('exit',[2]),('reduce',[1,2]),('all',[0,1,2])]:
        v=order[:,sel,:].sum((0,1));q=flow[:,sel,:].sum((0,1))
        out.update({k+'_'+t:r for t,r in dict(amount=v[0],fill=ratio(v[1],v[0]),first=ratio(v[4],v[0]),timely=ratio(q[0],v[0]),hours=ratio(q[1],v[0]*60),
            nocross=ratio(v[5],v[0]),nodepth=ratio(v[6]+v[7],v[0]),shortfall=ratio(q[3],q[2]),orders=v[8]).items()})
    return out
def run():
    base.write_frozen(failed/'failed_run.json',dict(protocol=digest(failed/'protocol.json'),error='初次核验遗漏第三仓的被动预留。使用原有预留减旧仓和需求较大者单列被动预留。未改动模拟、目标或任何候选。'))
    report.mkdir(exist_ok=True)
    p=read_json(folder/'protocol.json')
    p.update(strategy_id='Z8.WX03-evaluation-r2',data_visibility=dict(previous=digest(failed/'failed_run.json'),j29=verified(path('j28-29r3')),ledger=verified(folder),clocks=verified(study),code=digest(Path(__file__)),original=p['data_visibility']['sources']),
       scoring='事后复核。火与金分别用复合年化和下跌次数；木为经外部价格确认的成功恢复事件前5期平均复合收益，失败分列；土为日历水下均方根、恢复与63期离散；水为加密净减含清仓次收盘兑现、零目标遗留及第三仓超当前空间的旧仓。每项目标保留成本和反例。按观测周期和势能四象限分列下一期、21期未来幅度，不据此择时。仅回放同一批冻结规则；早期连续复利对照另列。')
    p['parameters']['historical']['jmix195']=sorted({r['key']for r in data(path('jmix195'),'metrics')if r['scenario']=='normal'})
    freeze(report,p)
    Z=dict(np.load(folder/'detail.npz'));C=dict(np.load(study/'clock.npz'))
    ds=Z['dates'].tolist();assert ds==C['dates'].tolist()
    ix={(q['cost'],q['key']):int(q['i'])for q in data(folder,'index')}
    dt=lambda d:date.fromisoformat(d)
    D=np.array([(dt(t)-dt(ds[0])).days for t in ds])
    assert np.allclose(Z['cal'][:,D],Z['nav'])
    r0=np.diff(C['price'][2]);M=C['mix21'][:-1]
    clocks=data(study,'repairs')
    book=[];reg=[];birth=[];inter=[];legacy=[];inherited=[];stress=[];native=[];window=[];cohort=[];pot=[];all_p=[]
    def origin(k,c,nav,cal,ref,panels=True):
        log=np.diff(np.log(nav));rr=np.diff(np.log(ref))
        for ph,l,h in spans:
            sl=slice(l,h);u=nav[l:h+1];v=ref[l:h+1]
            y=cal[D[l]:D[h]+1];years=(D[h]-D[l])/365.25
            row=dict(key=k,cost=c,phase=ph,**basic(u,y,v,years))
            for n in [5,21,42]:
                selected=[q for q in clocks if q['asset']=='mix'and int(q['fast'])==n and l<=int(q['index']) and int(q['index'])+21<=h]
                for good in [1,0]:
                    t=[int(q['index']) for q in selected if (float(q['outcome'])>0)==bool(good)]
                    result=np.array([nav[i+5]/nav[i]-1 for i in t])
                    value=lambda q:float(np.mean(q))if len(q)else None
                    b=dict(key=k,cost=c,phase=ph,n=n,positive=good,count=len(t),early=value(result),hit=value(result>0),late=value([nav[i+21]/nav[i]-1 for i in t]),down=value([min(nav[i:i+6])/nav[i]-1 for i in t]))
                    if panels:birth.append(b)
                    if n==21:row.update({('wood'if good else 'false')+label:b[m]for label,m in [('N','count'),('5','early'),('21','late'),('Hit','hit')]})
            row.update(expand=log[sl][M[sl]==1].mean(),contract=log[sl][M[sl]==3].mean())
            if not panels:
                legacy.append(row);continue
            i=ix[c,k];b=Z['book'][i,sl];o=Z['order'][i,sl];w=Z['flow'][i,sl];a=Z['inv'][i,sl];t=Z['trace'][i,sl]
            locked=t[:,1];prior=t[:,2];goal=t[:,3];room=t[:,0];release=(prior-goal).clip(0)
            passive=locked-np.maximum(prior,goal)
            assert min(passive)>=-1.e-9
            row.update(passive=passive.mean(),prior=prior.mean(),deployed=goal.mean(),recall_mean=release.mean())
            row.update(**water(o,w),gross=b[:,8].mean()/size,turn=b[:,10].sum()/years,fee=b[:,14].sum(),fund=b[:,15].sum(),stress=max(b[:,22]),over85=sum(b[:,22]>.85),
              q95pressure=np.quantile(b[:,22],.95),stale_days=sum(a[:,4]>1.e-6),stale_peak=max(a[:,4])/size,stale=a[:,4].mean()/size,unfilled=a[:,3].mean()/size,
              blocked=sum(b[:,18]),lock=locked.mean(),real3=(b[:,5]/size).mean(),unused3=b[:,9].mean()/size,room=room.mean(),
              excess_days=sum(prior>room+1.e-9),excess=(prior-room).clip(0).mean(),call_days=sum(release>1.e-10),recall=release.sum(),
              confirmed=t[:,5].sum()/size,recycled=t[:,7].sum()/size,pending=a[:,5].mean()/size,
              capital_margin=np.maximum(0.,room-locked).mean(),buy_bounded=sum(b[:,19]),cash=b[:,0].sum(),
              coin_cash=b[:,1].sum(),v7_cash=b[:,2].sum(),third_cash=b[:,3].sum())
            for l0 in ('light','heavy'):
                # Compare a given coin to its own 21-bar history. Global proxy is the basket median.
                valid=np.isfinite(C['volume'][sl,:3]).all(1)
                low=np.zeros(len(valid),bool);low[valid]=np.nanmedian(C['volume'][sl][valid],1)<1
                selected=valid&(low if l0=='light'else ~low)
                wt=water(o[selected],w[selected]);row[l0]=wt['reduce_timely'];row[l0+'_days']=sum(selected)
            book.append(row)
            for n in [126,252]:
                for side in ['head','tail']:
                    st=l+((h-l)%n if side=='tail' else 0)
                    for x in range(st,h-n+1,n):
                        r=slice(x,x+n+1)
                        def stats0(z):
                            cagr=(z[-1]/z[0])**(365.25/(D[x+n]-D[x]))-1
                            return cagr,risk(z)['dd']
                        a0,d0=stats0(nav[r]);a1,d1=stats0(ref[r])
                        window.append(dict(key=k,cost=c,phase=ph,n=n,side=side,first=ds[x],end=ds[x+n],both=int(a0>=a1 and d0<d1),win=int(a0*d1>a1*d0+1.e-12)))
            for n in [5,21,42]:
                for s0,name in enumerate(stages):
                    m=C['mix'+str(n)][sl]==s0
                    if not m.any():continue
                    active=log[sl][m];ref0=rr[sl][m]
                    reg.append(dict(key=k,cost=c,phase=ph,n=n,stage=name,days=sum(m),daily=active.mean(),log=active.sum(),diff=(active-ref0).sum(),tail=worst(np.expm1(active)),
                        gross=b[m,8].mean()/size,pressure=b[m,22].max(),exit=water(o[m],w[m])['reduce_timely']))
            for s0,name in enumerate(states):
                m=C['potential12'][sl]==s0
                if not m.any():continue
                pp=np.flatnonzero(m)+l;pp=pp[(pp+21<=h)&~((pp<982)&(pp+21>982))]
                item=dict(key=k,cost=c,phase=ph,state=name,days=sum(m),daily=log[sl][m].mean(),diff=sum(log[sl][m]-rr[sl][m]),gross=b[m,8].mean()/size,tail=worst(np.expm1(log[sl][m])),samples=len(pp))
                if len(pp):
                    pth=nav[pp[:,None]+np.arange(22)]/nav[pp,None]-1
                    item.update(mfe=pth.max(1).mean(),mae=-pth.min(1).mean(),end=pth[:,-1].mean(),median=np.median(pth[:,-1]))
                pot.append(item)
    for (c,k),i in ix.items():
        origin(k,c,Z['nav'][i],Z['cal'][i],Z['nav'][ix[c,j1]])
    for tag,d,a,n in family:
        keys=[k for k,v in p['variants'].items()if v==tag]
        previous=read_json(path(a)/'results.json')['results']
        prior=data(path(a),'summary')
        nat=data(path(n),'native')
        for key in keys:
            for c in cost:
                y=next(q for q in nat if q['key']==key and q['cost']==c)
                native.append(dict(key=key,cost=c,ret=y['total'],dd=y['dd'],v7=y.get('v7_fill',y.get('V7_fill')),third=y['third_fill'],crypto=y['crypto_fill']))
                if key==j1:continue
                hist=previous['diagnostics'][key]['local'];diag=next(q for q in prior if q['key']==key and q['cost']==c)
                inherited.append(dict(key=key,cost=c,family=tag,status=hist['status'],pbo=previous['pbo']['all8']['pbo'],
                    matched=diag['matched'],adjacent=diag['near'],best=diag['top1'],top3=diag['top3'],positive=diag['positive'],
                    after3=diag['after3'] if int(diag['positive'])>=3 else None,**{'gate_'+x:y for x,y in hist['gates'].items()}))
        for q,v,cal,b,o in load_reference(tag,keys,cases[1:]):
            k=q['key'];c=q['cost'];i=ix[c,k]
            stress.append(dict(key=k,cost=c,shock=q['scenario'],relative=v[-1]/Z['nav'][i,-1]-1,cagr=(v[-1]/v[0])**(365.25/D[-1])-1,
                dd=risk(cal)['dd'],peak=b[:,22].max(),over85=sum(b[:,22]>.85),fill=o[:,1].sum()/o[:,0].sum(),es=worst(np.diff(v)/v[:-1])))
        if tag!='j30':
            m=data(path(d),'metrics')
            with np.load(path(d)/'paths.npz')as z:
                vv=z['nav'];dd=z['cal']
                for i,q in enumerate(m):
                    if q['scenario']=='compound'and q['key'] in keys:
                        all_p.append(dict(key=q['key'],cost=q['cost'],cagr=(vv[i,-1]/vv[i,0])**(365.25/D[-1])-1,dd=risk(dd[i])['dd']))
    found=set()
    for name in early+['j28-29r3']:
        d=path(name);verified(d);m=data(d,'metrics')
        with np.load(d/'paths.npz')as z:
            assert z['dates'].tolist()==ds
            vv=z['nav'];dd=z['cal']
        for c in cost:
            ref=next(i for i,q in enumerate(m)if q['key']==j1 and q['scenario']=='normal'and q['cost']==c)
            for i,q in enumerate(m):
                k=q['key']
                if q['scenario']!='normal'or q['cost']!=c:continue
                if name=='j28-29r3'and k in fixed.mains:
                    all_p.append(dict(key=k,cost=c,cagr=(vv[i,-1]/vv[i,0])**(365.25/D[-1])-1,dd=risk(dd[i])['dd']))
                if name not in early or (c,k)in found or (k!=j1 and k not in p['parameters']['historical'][name] and name!='jmix195'):continue
                assert abs(vv[i,0]-100000)<1.e-6
                np.testing.assert_allclose(vv[i],dd[i,D],rtol=1.e-10)
                origin(k,c,vv[i],dd[i],vv[ref],False)
                found.add((c,k))
    assert len(stress)==len(ix)*5 and len(all_p)==len(ix)
    for n,rows in [('scores',book),('phase',reg),('opportunity',pot),('starts',birth),('legacy',legacy),('prior',inherited),('native',native),('stress',stress),('window',window),('compound',all_p)]:
        rowsave(report,n+'.csv',rows)
    finish(report,dict(count=len(ix),legacy=len(found),forward=0));print(verified(report))
if __name__=='__main__':run()
