"""WX13/14. Full account risk, outcomes, exposure and robustness audit."""
from .z8_wx14_add_check import *
from . import z8_wx14_eval as initial
from . import z8_wx08_eval_r2 as core7
from .z8_wx14_overlap import extra as overlap_dir
from .z8_wx14_add_calendar import challenge
from .z8_wx14_lead_r2 import predict
extended=main
late_path=path
from .z8_wx06_eval import cal,metric,segments,risk,rate,blocks,matched,ratio
from .z8_wx03_review_r2 import basic
def extra(z,ref,l,r,ds):
    sl=slice(l,r)
    a=z['stage'][sl];p=z['peaks'][sl];h=z['severe'][sl];x=z['first'][sl]
    gap=z['sales'][sl].sum((1,2));left=(gap[:,0]-gap[:,1]).clip(min=0)
    buys=z['bought'][sl]
    amount=np.minimum(left,buys)
    joint=(a[:,5]>0)&(a[:,6]>0)
    basehot=ref['peaks'][sl,2]>=.85
    exposure=ref['severe'][sl,0]>=1.
    missed=a[:,7]>1.e-8
    assert np.allclose(a[missed,7],a[missed,9]+a[missed,10],atol=1.e-6)
    assert np.all(a[:,11]<=a[:,5]-a[:,10]+1.e-6)
    assert np.all(a[:,12]<=a[:,5]-a[:,7]+1.e-6)
    y=z['nav'][l:r+1];b=ref['nav'][l:r+1]
    log=np.diff(np.log(y/b));loss=ref['book'][sl,0]<0
    P=z['roll'][sl];old=P[:,1]>1.e-6
    more=(P[:,8]-P[:,7])>1.e-7;less=(P[:,8]-P[:,7])< -1.e-7
    budget=z['budget'][sl]
    return dict(mean_loss=budget[:,7].mean(),max_loss=budget[:,7].max(),mean_after=budget[:,9].mean(),max_after=budget[:,9].max(),days_expand=sum(budget[:,11]>.01),days_tighten=sum(budget[:,12]>.01),extra_buy=budget[:,11].sum(),frozen_buy=budget[:,12].sum(),stock_days=sum(budget[:,13]>1.e-7),stock_max=budget[:,13].max(),old_days=sum(old),old_added=sum(old&(a[:,5]>0)),old_notional=P[:,1].sum(),old_peak=P[:,1].max(),multi=sum(P[:,2]>=2),
        oldest=P[:,2].max(),age_reserve=P[:,3].sum(),extra_lock=P[:,4].sum(),tighter_days=sum(P[:,4]>1.e-6),
        partial=sum((P[:,8]>0)&(P[:,8]<1)),base_clip=sum(P[:,7]<1),increase=sum(more),decrease=sum(less),boost_change=sum(abs(P[:,12]-P[:,13])>1.e-7),
        inc=((P[:,8]-P[:,7])*P[:,9]).sum(),pre85=sum(P[:,10]>=.85),post85=sum(P[:,11]>=.85),cut_days=(a[:,4]>1.e-6).sum(),capital_cut=a[:,4].sum(),max_cut=a[:,3].max(),avg_cut=a[:,3].mean(),
        scheduled=a[:,7].sum(),unlocked=a[:,9].sum(),deferred=a[:,10].sum(),sell_ok=a[:,8].sum(),stages=missed.sum(),blocked=(a[:,10]>1.e-6).sum(),paired=joint.sum(),
        simultaneous=amount.sum(),max_both=amount.max(),init_peak=x[:,1].max(),init85=sum(x[:,1]>=.85),
        breach=h[:,0].max(),fail=sum(h[:,0]>=1.),fail0=sum(x[:,2]>=1.),failnew=sum(h[:,1]>=1.),
        never=sum(exposure&(h[:,0]<1)),created=sum((~exposure)&(h[:,0]>=1)),saved=sum(basehot&(p[:,2]<.85)),new=sum((~basehot)&(p[:,2]>=.85)),
        shockgap=np.maximum(h[:,0]-1,0).sum(),worst_sim=ds[l+np.argmax(h[:,0])],
        cost_up=log[~loss].sum(),gain_down=log[loss].sum(),hitlog=log[basehot].sum(),restlog=log[~basehot].sum(),tail5=log[rate(b)<=np.quantile(rate(b),.05)].sum(),
        buyturn=z['order'][sl,0,0].sum(),achieved=buys.sum(),newpressure=(p[:,2]-x[:,1]).mean(),over_hold=left.sum())
def run():
    final.mkdir(exist_ok=True)
    check_paths()
    p=read_json(out/'protocol.json')
    p.update(strategy_id='Z8.WX14-add-eval',data_visibility=dict(sources={v.name:verified(v) for v in (out,test,native,folder,study,old.final,overlap_dir,core7.final,archive.final,challenge,twelve.final,ten.final,estimate,exitroot,market,predict,initial.final)},script=digest(Path(__file__))))
    p['parameters'].update(matched='同成本同期每仓按平均名义较小值缩小已含成本净损益，未投为现金。原账本费用保留，非另做下单。固定同预留现金剔除第三仓净贡献，V7缩放费仍保留。核对真实成交分母与原J01同日同币同类共同请求。',bootstrap='连续块63/126期各5000次按共同收益对数差重采样，种子31075。')
    freeze(final,p)
    ds=read_json(du.signal.sleeves/'ledger.json')['main']['dates'];D=np.array([(date.fromisoformat(d)-date.fromisoformat(ds[0])).days for d in ds])
    C=dict(np.load(study/'clock.npz'));assert ds==C['dates'].tolist()
    repair=[v for v in data(study,'repairs')if v['asset']=='mix'and v['fast']=='21']
    tab=[];phases=[];stocks=[];riskdays=[];tapes=[];mapping=[]
    books={};mats={};allrows=[];more={}
    for c in cost:
        for s in cases:
            for k in (names if s=='normal'else extended):
                z=dict(np.load(late_path(k,c,s)))
                if k=='J01':ref=z
                if s=='normal':books[c,k]=z
                info=dict(cost=c,key=k,case=s)
                mapping.append(dict(i=len(tapes),**info));tapes.append(z)
                for ph,l,r in spans:
                    tag=dict(**info,phase=ph)
                    tab.append(metric(z,ref,ds,C,D,repair,l,r,tag)|extra(z,ref,l,r,ds))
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
    store(final/'summary.npz',dates=ds,**{n:np.stack([z[n]for z in tapes]) for n in ['nav','cal','peaks','book','sales','bought','inv','trace','order','flow','stage','severe','first','roll','budget']})
    info={(q['cost'],q['key'],q['case'],q['phase']):q for q in tab}
    print('metrics',len(tab),flush=True)
    bas=lambda c,k:books[c,k]['nav']
    mats={c:np.stack([rate(bas(c,k))for k in names],1)for c in cost}
    idx=data(folder,'index')
    joint={}
    with np.load(folder/'detail.npz')as z:
        for c in cost:
            existing=[q for q in idx if q['cost']==c and q['key']!=j1]
            keys=[*names,*[q['key']for q in existing]]
            joint[c]=np.column_stack([mats[c],*[rate(z['nav'][int(q['i'])])for q in existing]])
    with np.load(old.final/'summary.npz')as z:
        meta=data(old.final,'index')
        assert z['dates'].tolist()==ds
        for c in cost:
            prior=[q for q in meta if q['cost']==c and q['key']!='J01'and q['case']=='normal']
            joint[c]=np.column_stack([joint[c],*[rate(z['nav'][int(q['i'])])for q in prior]])
        keys=keys+['WX06-'+q['key']for q in prior]
    with np.load(core7.final/'summary.npz')as z:
        meta=data(core7.final,'index')
        for c in cost:
            extra7=[q for q in meta if q['cost']==c and q['key']!='J01' and q['case']=='normal']
            joint[c]=np.column_stack([joint[c],*[rate(z['nav'][int(q['i'])])for q in extra7]])
        keys=keys+['WX07-'+q['key']for q in extra7]
    with np.load(archive.final/'summary.npz')as z:
        meta=data(archive.final,'index')
        for c in cost:
            combined=[q for q in meta if q['cost']==c and q['key']!='J01'and q['case']=='normal']
            joint[c]=np.column_stack([joint[c],*[rate(z['nav'][int(q['i'])])for q in combined]])
        keys=keys+['WX08-'+q['key']for q in combined]
    with np.load(ten.final/'summary.npz')as z:
        meta=data(ten.final,'index')
        assert z['dates'].tolist()==ds
        for c in cost:
            add10=[q for q in meta if q['cost']==c and q['key']not in refs+['B50','J20-50']and q['case']=='normal']
            joint[c]=np.column_stack([joint[c],*[rate(z['nav'][int(t['i'])])for t in add10]])
        keys=keys+['WX10-'+q['key']for q in add10]
    with np.load(twelve.final/'summary.npz')as z:
        meta=data(twelve.final,'index');assert z['dates'].tolist()==ds
        for c in cost:
            q12=[q for q in meta if q['cost']==c and q['key']not in refs and q['case']=='normal']
            joint[c]=np.column_stack([joint[c],*[rate(z['nav'][int(t['i'])])for t in q12]])
        keys=keys+['WX12-'+q['key']for q in q12]
    with np.load(initial.final/'summary.npz')as z:
        meta=data(initial.final,'index')
        for c in cost:
            first14=[q for q in meta if q['cost']==c and q['key']not in refs and q['case']=='normal']
            joint[c]=np.column_stack([joint[c],*[rate(z['nav'][int(q['i'])])for q in first14]])
        keys=keys+['WX14-'+q['key']for q in first14]
    assert len(keys)==175,len(keys)
    pb={};stat=[];verdict={};folds=[];gates=[];season=[];raw=[]
    for group,table,nm in [('local',mats,names),('history',joint,keys)]:
        for n in [6,8]:
            outcome=gate.audit.pbo(table,n,nm)
            outcome['ties']=sum(s['rank_fraction']==.5 for s in outcome['splits'])
            pb[group+str(n)]=outcome
    re=data(test,'replays')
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
            high=gate.dsr(joint[c],names.index(k),2611+110+len(variants))
            match.append(a['matched']>1.e-10 and a['matchcal']>1.e-10)
            late=None
            if k in center:
                dl=info[c,k,'delay','all'];db=info[c,'J01','delay','all'];late=dl['relative']
                delayed.append(late>1.e-10 and dl['calmar']>db['calmar']+1.e-10)
            full.append(better(k,c))
            gain=a['cagr']-b['cagr'];save=b['dd']-a['dd']
            large.append((gain>=.20 and save>=-1.e-10,gain>=0 and save>=.05))
            walk.append(all(yes(t)for t in re if t['cost']==c and t['tag'].startswith('walk')) and v[-1]/v[631]>ref[-1]/ref[631] and cal(v[631:],ds[631:])>cal(ref[631:],ds[631:]))
            er=[q for q in re if q['key']==k and q['cost']==c and q['tag'].startswith('omit-')]
            om[c]={ds[regions[int(q['tag'].split('-')[1])][0]]:yes(q)for q in er if q['tag'].count('-')==1}
            one=min([float(q['rel'])for q in er if q['tag'].count('-')==1],default=None)
            three=min([float(q['rel'])for q in er if q['tag'].count('-')==3],default=None)
            omitdays=min([float(q['rel'])for q in re if q['key']==k and q['cost']==c and q['tag'].startswith('dates-')],default=None)
            annual=min([float(q['rel'])for q in re if q['key']==k and q['cost']==c and q['tag'].startswith('year-')],default=None)
            for n in (63,126):
                bt=blocks(np.diff(log),n,np.random.default_rng(31075))
                season.append(dict(cost=c,key=k,n=n,positive=(bt>0).mean(),p05=np.quantile(bt,.05),p95=np.quantile(bt,.95)))
            stat.append(dict(cost=c,key=k,relative=a['relative'],days3=omitdays,worst_year=annual,matched=a['matched'],delay=late,omit1=one,omit3=three,adjacent=sum(adjacent)if adjacent else None,dsr_local=local['adjusted'],dsr=dsr[c]['adjusted'],trials=high['adjusted'],**gate.concentration(evt),**{n:s['wins']for n,s in w[c].items()},**{n+'both':sum(t['joint']for t in s['rows'])for n,s in w[c].items()}))
        def decide(complete):
            return gate.decide(w,dsr,max(u['pbo']for u in pb.values()),adjacent,all(match),all(delayed)if delayed else None,all(full),complete=complete,independent_events=events,omissions=om,walk_forward=all(walk) if k in center else None,original_limits=any(all(v)for v in zip(*large)))
        audit=decide(False);known=decide(True)
        def safety(c):
            a,b=[info[h,k0,'normal','all']for h,k0 in [(c,k),(c,'J01')]]
            return a['fail']<=b['fail'] and a['hot']<=b['hot'] and a['uplift']<=b['uplift']+1.e-10 and (a['hot']<b['hot'] or a['uplift']<b['uplift']-1.e-10)
        audit['gates']['pressure']=gate.gate(all(safety(c)for c in cost))
        audit['status']=gate.verdict(audit['gates'])
        gates.append(dict(key=k,status=audit['status'],**audit['gates'],available_pbo=known['gates']['pbo'],available_dsr=known['gates']['dsr']))
        verdict[k]=dict(status=audit,available=known,dsr=dsr,windows=w,events=events,omissions=om)
    cmp=[]
    for k,c,ctrl,(ph,l,r) in product(names,cost,refs,spans):
        z=books[c,k];b=books[c,ctrl];sl=slice(l,r);sd=slice(l,r+1)
        a0=info[c,k,'normal',ph];b0=info[c,ctrl,'normal',ph]
        cmp.append(dict(cost=c,key=k,reference=ctrl,phase=ph,relative=a0['multiple']/b0['multiple']-1,annual=a0['cagr']-b0['cagr'],dd=a0['dd']-b0['dd'],peak=a0['uplift']-b0['uplift'],failure=a0['fail']-b0['fail'],**matched(z['book'][sl],b['book'][sl],ds[sd])))
    rowsave(final,'paired.csv',cmp)
    comparisons=[];boundary=[];daily=[]
    for q in data(native,'compare'):
        t=next(v for v in data(native,'compare')if v['cost']==q['cost']and v['key']=='J01'and v['group']==q['group'])
        q.update(rel=(1+float(q['total']))/(1+float(t['total']))-1,ddd=float(q['dd'])-float(t['dd']))
        comparisons.append(q)
    blocked=data(challenge,'summary')
    for c,k in product(cost,names):
        a=books[c,k];x=a['roll'];u=a['peaks'];e=a['severe']
        flag=np.flatnonzero((a['budget'][:,13]>1.e-5)|(a['budget'][:,11]>.01)|(a['budget'][:,12]>.01)|(abs(x[:,7]-x[:,8])>1.e-7)|(x[:,7]<1)|(abs(x[:,12]-x[:,13])>1.e-7)|(x[:,4]>1.e-6)|(u[:,2]>=.85)|(e[:,0]>=1.))
        for i in flag:
            boundary.append(dict(cost=c,key=k,day=ds[i],peak=u[i,2],heavy=e[i,0],oldest=x[i,2],stale=x[i,1],lock=x[i,4],risk=a['budget'][i,7],stock=a['budget'][i,13],original_x=a['budget'][i,10],risk_after=a['budget'][i,9],ord0=x[i,7],ord=x[i,8],raw=x[i,9],plan_stress=x[i,11],boost0=x[i,12],boost=x[i,13],order=a['stage'][i,5],filled=a['bought'][i],one=np.log(a['nav'][i+1]/a['nav'][i])-np.log(bas(c,'J01')[i+1]/bas(c,'J01')[i])))
        for threshold in [1.,1.1,1.25]:
            series=a['peaks'][:,0] if threshold==1 else a['peaks'][:,2] if threshold==1.1 else a['severe'][:,0]
            for level in [.85,1.]:
                for i,j in np.flatnonzero(np.diff(np.r_[False,series>=level,False].astype(int))).reshape(-1,2):
                    daily.append(dict(cost=c,key=k,start=ds[i],last=ds[j-1],days=j-i,shock=threshold,line=level,peak=max(series[i:j])))
    rowsave(final,'episodes.csv',daily);rowsave(final,'decision.csv',boundary);rowsave(final,'baskets.csv',comparisons)
    cleanrows=[{n:v[n]for n in 'cost key phase anchor relative dd uplift hot exceed fail breach failnew simultaneous'.split()}for v in blocked]
    rowsave(final,'calendar.csv',cleanrows)
    for n,t in [('robust',stat),('gates',gates),('windows',folds),('blocks',season)]:rowsave(final,n+'.csv',t)
    finish(final,du.u.r.clean(dict(pbo=pb,decision=verdict,retain=j1,forward=0,cumulative_family_complete=False)))
    print(verified(final))
if __name__=='__main__':run()
