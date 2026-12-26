"""WX06 evidence across market regimes, risk, inventory, execution and robustness."""
from .z8_wx06_isolation import *
from .z8_wx06_native_r2 import short as native
from .z8_wx03_review_r2 import basic,risk,water,ratio
from .z8_j17_evidence import blocks
from collections import defaultdict
def cal(v,ds):return gate.engine.nav_stats(v,ds)['calmar']
def rate(v):return np.diff(v)/v[:-1]
def index(x):return np.r_[1.,np.cumprod(1.+x)]
def matched(a,b,ds):
    x,y=[z[:,[6,7,5]].mean(0)for z in (a,b)]
    low=np.minimum(x,y)
    ya,yb=[index(r[:,1:4]@(low/m)/size)for r,m in ((a,x),(b,y))]
    return dict(matched=ya[-1]/yb[-1]-1,matchcal=cal(ya,ds)-cal(yb,ds),cscale=low[0]/x[0],bscale=low[0]/y[0],
        match3=low[2]/x[2],base3=low[2]/y[2],match7=low[1]/x[1],base7=low[1]/y[1])
def metric(z,b,ds,C,D,repair,l,r,info):
    sl=slice(l,r);sd=slice(l,r+1)
    q=z['sales'][sl];ref=b['sales'][sl]
    w=np.minimum(q[:,:,:,0],ref[:,:,:,0])
    def fill(u):return np.divide(u[:,:,:,1],u[:,:,:,0],out=np.zeros_like(w),where=u[:,:,:,0]>0)
    diff=w*(fill(q)-fill(ref))
    v=z['nav'][sd];v0=b['nav'][sd];u=z['cal'][D[l]:D[r]+1];yr=(D[r]-D[l])/365.25
    a=basic(v,u,v0,yr);a.update(water(z['order'][sl],z['flow'][sl]))
    O=z['order'][sl];B=z['book'][sl];B0=b['book'][sl];p=z['peaks'][sl];T=z['trace'][sl]
    assert np.all(T[:,1]+1.e-9>=np.maximum(T[:,2],T[:,3]))
    need=np.maximum(0.,T[:,2]-T[:,3])*size
    cash=np.minimum(T[:,5],need)
    gap=(q[:,:,:,0]-q[:,:,:,1]).sum((1,2))
    rem=gap>1.e-6;old=z['inv'][sl,4]
    hot=(p[:,2]>.85)
    below=(u<np.maximum.accumulate(u)*(1-1.e-12))
    underwater=max([0]+list(np.diff(np.flatnonzero(np.r_[True,~below,True]))-1))
    # Keep V7 resize costs in both same-reserve comparisons.
    fixedcash=index((B[:,0]-B[:,3])/size);refcash=index((B0[:,0]-B0[:,3])/size)
    a.update(**info,**matched(B,B0,ds[sd]),under_days=underwater,turn=B[:,10].sum()/yr,fees=B[:,[14,16,17]].sum(),fund=B[:,15].sum(),
        equity_cash=B[:,0].sum(),crypto=B[:,1].sum(),v7=B[:,2].sum(),third=B[:,3].sum(),gross=B[:,8].mean()/size,reserve=B[:,4].mean()/size,active3=B[:,5].mean()/size,
        need=need.sum(),calls=(need>1.e-6).sum(),cover=ratio(cash.sum(),need.sum()),same_cash=fixedcash[-1]/refcash[-1]-1,
        missed=rem.sum(),miss_sum=gap.sum(),miss_peak=gap.max(),overlap=(rem&(z['bought'][sl]>1.e-6)).sum(),open_exit=(old>1.e-6).sum(),exit_stuck=old.sum(),
        close_max=B[:,22].max(),close85=sum(B[:,22]>.85),pressure=p[:,0].max(),peak85=sum(p[:,0]>.85),uplift=p[:,2].max(),hot=sum(hot),hot_left=(hot&rem).sum(),
        hot_sum=gap[hot].sum(),exceed=sum(p[:,2]>=1.),newfirst=p[:,3].max(),new85=sum(p[:,3]>.85),new100=sum(p[:,3]>=1.),max_day=ds[l+np.argmax(p[:,2])],
        changed=sum(np.max(abs(z['chosen'][sl]-b['chosen'][sl]),axis=1)>1.e-5),over=z['inv'][sl,2].mean(),closeclip=sum(B[:,18]),
        matchrate=ratio(diff.sum(),w.sum()),matchsell=ratio(diff[:,:,0].sum(),w[:,:,0].sum()),matchexit=ratio(diff[:,:,1].sum(),w[:,:,1].sum()),coverage=ratio(w.sum(),ref[:,:,:,0].sum()))
    for good in [True,False]:
        dates=[int(i['index'])for i in repair if (float(i['outcome'])>0)==good and l<=int(i['index']) and int(i['index'])+21<=r]
        a['wood'if good else 'false']=np.mean([z['nav'][t+5]/z['nav'][t]-1 for t in dates])if dates else None
        a['early'if good else 'failed']=len(dates)
    return a
def segments(z,b,info,C,l,r):
    q=z['sales'];g=np.diff(np.log(z['nav']/b['nav']))
    for tag,labels0 in [('mix21',['修复','扩张','转弱','收缩']),('potential12',['双低','上高下低','上低下高','双高'])]:
        for i,label in enumerate(labels0):
            mask=np.zeros(1300,bool);mask[l:r]=C[tag][l:r]==i
            v=q[mask].sum((0,1,2));left=q[mask,:,:,0]-q[mask,:,:,1]
            yield dict(**info,group=tag,state=label,n=mask.sum(),sales=v[0],rate=ratio(v[1],v[0]),gap=left.sum(),rel_log=g[mask].sum(),high=sum(z['peaks'][mask,2]>.85))
def run():
    final.mkdir(exist_ok=True)
    check_paths()
    p=read_json(out/'protocol.json')
    p.update(strategy_id='Z8.WX06-eval',data_visibility=dict(sources={v.name:verified(v) for v in (out,test,xdir,native,folder,study)},script=digest(Path(__file__))))
    p['parameters'].update(matched='同成本同期每仓按平均名义较小值缩小已含成本净损益，未投为现金。原账本费用保留，非另做下单。固定同预留现金剔除第三仓净贡献，V7缩放费仍保留。核对真实成交分母与原J01同日同币同类共同请求。',bootstrap='连续块63/126期各5000次按共同收益对数差重采样，种子31075。')
    freeze(final,p)
    ds=read_json(du.signal.sleeves/'ledger.json')['main']['dates'];D=np.array([(date.fromisoformat(d)-date.fromisoformat(ds[0])).days for d in ds])
    C=dict(np.load(study/'clock.npz'));assert ds==C['dates'].tolist()
    repair=[v for v in data(study,'repairs')if v['asset']=='mix'and v['fast']=='21']
    tab=[];phases=[];stocks=[];riskdays=[];tapes=[];mapping=[]
    books={};mats={};allrows=[];more={}
    for c in cost:
        for s in cases:
            for k in (names if s=='normal'else main):
                z=dict(np.load(path(k,c,s)))
                if k=='J01':ref=z
                if s=='normal':books[c,k]=z
                info=dict(cost=c,key=k,case=s)
                mapping.append(dict(i=len(tapes),**info));tapes.append(z)
                for ph,l,r in spans:
                    tag=dict(**info,phase=ph)
                    tab.append(metric(z,ref,ds,C,D,repair,l,r,tag))
                    if s!='normal':continue
                    phases.extend(segments(z,ref,tag,C,l,r))
                    for j in range(4):
                        for flag in range(2):
                            item=z['sales'][l:r,j,flag]
                            rq,fast,all0,px=item.sum(0)
                            stocks.append(dict(**tag,asset=coins[j],exit=flag,request=rq,timely=ratio(fast,rq),fill=ratio(all0,rq),days=sum(item[:,0]>0),late=sum(item[:,0]-item[:,1]>1.e-6)))
                for i in np.flatnonzero(z['peaks'][:,3]>=.85):
                    item=z['sales'][i].sum((0,1))
                    riskdays.append(dict(**info,day=ds[i],pressure=z['peaks'][i,0],strong=z['peaks'][i,2],first=z['peaks'][i,3],sell=item[0],filled=item[1],buy=z['bought'][i]))
    for name,rows0 in [('metrics',tab),('phase',phases),('coins',stocks),('pressure',riskdays),('index',mapping)]:rowsave(final,name+'.csv',rows0)
    store(final/'summary.npz',dates=ds,**{n:np.stack([z[n]for z in tapes]) for n in ['nav','cal','peaks','book','sales','bought','inv','trace','order','flow']})
    info={(q['cost'],q['key'],q['case'],q['phase']):q for q in tab}
    print('metrics',len(tab),flush=True)
    ords=defaultdict(list)
    for o in data(xdir,'orders'):ords[o['cost'],o['key']].append(o)
    for c,k in product(cost,names):
        for ph,l,r in spans:
            for flag in [0,1,2]:
                qq=[o for o in ords[c,k]if l<=int(o['i'])<r and (flag==2 or int(o['exit'])==flag)]
                sums={n:sum(float(t[n])for t in qq)for n in 'requested before after price extra saved_fee net'.split()}
                extra=np.array([float(t['extra'])for t in qq])
                allrows.append(dict(cost=c,key=k,phase=ph,flag=flag,**sums,orders=len(qq),gain=extra.clip(min=0).sum(),loss=extra.clip(max=0).sum(),wins=sum(extra>1.e-6),losses=sum(extra< -1.e-6)))
    rowsave(final,'same.csv',allrows)
    bas=lambda c,k:books[c,k]['nav']
    mats={c:np.stack([rate(bas(c,k))for k in names],1)for c in cost}
    idx=data(folder,'index')
    joint={}
    with np.load(folder/'detail.npz')as z:
        for c in cost:
            old=[q for q in idx if q['cost']==c and q['key']!=j1]
            keys=[*names,*[q['key']for q in old]]
            joint[c]=np.column_stack([mats[c],*[rate(z['nav'][int(q['i'])])for q in old]])
    pb={};stat=[];verdict={};folds=[];gates=[];season=[];raw=[]
    for group,table,nm in [('local',mats,names),('history',joint,keys)]:
        for n in [6,8]:
            outcome=gate.audit.pbo(table,n,nm)
            outcome['ties']=sum(s['rank_fraction']==.5 for s in outcome['splits'])
            pb[group+str(n)]=outcome
    re=data(test,'replays')
    X=dict(np.load(xdir/'paths.npz'))
    xv={(t['cost'],t['key'],t['tag']):i for i,t in enumerate(data(xdir,'paths'))}
    for (c,k,t),i in xv.items():
        v=X['nav'][i];b=bas(c,'J01') if t not in cases else np.load(path('J01',c,t))['nav']
        if t.startswith('omit'):
            re.append(dict(cost=c,key=k,tag=t,rel=v[-1]/b[-1]-1,dcal=cal(v,ds)-cal(b,ds)))
        else:
            for ph,l,r in spans:
                sl=slice(l,r+1)
                raw.append(dict(cost=c,key=k,case=t,phase=ph,rel=v[r]/v[l]/(b[r]/b[l])-1,dcal=cal(v[sl],ds[sl])-cal(b[sl],ds[sl]),dd=risk(X['cal'][i,D[l]:D[r]+1])['dd']))
    rowsave(final,'isolation.csv',raw);rowsave(final,'withdrawals.csv',re)
    def better(k,c):return cal(bas(c,k),ds)>cal(bas(c,'J01'),ds)+1.e-10
    def yes(t):return float(t['dcal'])>1.e-10 and float(t['rel'])>1.e-10
    for k in variants:
        w={};dsr={};om={};events={};match=[];delayed=[];full=[];large=[];walk=[]
        adjacent=[all(better(h,c)for c in cost)for h in neighbors.get(k,[])]
        for c in cost:
            a=info[c,k,'normal','all'];b=info[c,'J01','normal','all']
            v=bas(c,k);ref=bas(c,'J01')
            log=np.log(v/ref)
            evt=events[c]={ds[l]:float(log[r]-log[l])for l,r in regions}
            assert abs(sum(evt.values())-log[-1])<1.e-9
            w[c]={f'{n}-{side}':gate.windows(ds,v,ref,n,side=='tail')for n in [126,252] for side in ['head','tail']}
            for ph,l,r in spans[1:]:
                for n,side in product([126,252],['head','tail']):
                    x=gate.windows(ds[l:r+1],v[l:r+1],ref[l:r+1],n,side=='tail')
                    folds.append(dict(key=k,cost=c,phase=ph,width=n,side=side,n=x['count'],wins=x['wins'],status=x['status']))
            local=gate.dsr(mats[c],names.index(k),len(names))
            dsr[c]=gate.dsr(joint[c],names.index(k),len(keys))
            high=gate.dsr(joint[c],names.index(k),2611+len(variants))
            match.append(a['matched']>1.e-10 and a['matchcal']>1.e-10)
            late=None
            if k in center:
                dl=info[c,k,'delay','all'];db=info[c,'J01','delay','all'];late=dl['relative']
                delayed.append(late>1.e-10 and dl['calmar']>db['calmar']+1.e-10)
            elif k in post:
                dl=next(x for x in raw if x['cost']==c and x['key']==k and x['case']=='delay' and x['phase']=='all')
                late=dl['rel'];delayed.append(yes(dl))
            full.append(better(k,c))
            gain=a['cagr']-b['cagr'];save=b['dd']-a['dd']
            large.append((gain>=.20 and save>=-1.e-10,gain>=0 and save>=.05))
            walk.append(all(yes(t)for t in re if t['cost']==c and t['tag'].startswith('walk')) and v[-1]/v[631]>ref[-1]/ref[631] and cal(v[631:],ds[631:])>cal(ref[631:],ds[631:]))
            er=[q for q in re if q['key']==k and q['cost']==c and q['tag'].startswith('omit-')]
            om[c]={ds[regions[int(q['tag'].split('-')[1])][0]]:yes(q)for q in er if q['tag'].count('-')==1}
            one=min([float(q['rel'])for q in er if q['tag'].count('-')==1],default=None)
            three=min([float(q['rel'])for q in er if q['tag'].count('-')==3],default=None)
            lock=next(x['rel']for x in raw if x['cost']==c and x['key']==k and x['case']=='locked'and x['phase']=='all')
            for n in (63,126):
                bt=blocks(np.diff(log),n,np.random.default_rng(31075))
                season.append(dict(cost=c,key=k,n=n,positive=(bt>0).mean(),p05=np.quantile(bt,.05),p95=np.quantile(bt,.95)))
            stat.append(dict(cost=c,key=k,relative=a['relative'],locked=lock,matched=a['matched'],delay=late,omit1=one,omit3=three,adjacent=sum(adjacent)if adjacent else None,dsr_local=local['adjusted'],dsr=dsr[c]['adjusted'],trials=high['adjusted'],**gate.concentration(evt),**{n:s['wins']for n,s in w[c].items()},**{n+'both':sum(t['joint']for t in s['rows'])for n,s in w[c].items()}))
        def decide(complete):
            return gate.decide(w,dsr,max(u['pbo']for u in pb.values()),adjacent,all(match),all(delayed)if delayed else None,all(full),complete=complete,independent_events=events,omissions=om,walk_forward=all(walk) if k in center else None,original_limits=any(all(v)for v in zip(*large)))
        audit=decide(False);known=decide(True)
        gates.append(dict(key=k,status=audit['status'],**audit['gates'],available_pbo=known['gates']['pbo'],available_dsr=known['gates']['dsr']))
        verdict[k]=dict(status=audit,available=known,dsr=dsr,windows=w,events=events,omissions=om)
    for n,t in [('robust',stat),('gates',gates),('windows',folds),('blocks',season)]:rowsave(final,n+'.csv',t)
    finish(final,du.u.r.clean(dict(pbo=pb,decision=verdict,retain=j1,forward=0,cumulative_family_complete=False)))
    print(verified(final))
if __name__=='__main__':run()
