"""Z8.351-354: shrink dependence on a single ranking or on levered trend episodes."""
from .z8_pace_run import *
from . import z8_pace_run as pace,z8_durable_sleeve as guard
orig304=pace.main[3]
root=pre.root.with_name('z8-durable351-354_20261225')
audit=root.with_name('z8-durable354-audit_20261225')
native=root.with_name('z8-durable354-native_20261225')
main=[];cfg={};controls=[]
for n,tag,vote,bounded in [(351,'vote',True,False),(352,'capital',False,True),(353,'both',True,True),(354,'equal',False,False)]:
    for suffix,cap0 in [('',.15),('-lo',.12),('-hi',.18)]:
        k=f'Z8.{n}-{tag}{suffix}@0.1.0'
        cfg[k]=dict(pace.cfg[orig304],kind=tag,vote=vote,bounded=bounded,cap=cap0)
        if not suffix:main.append(k)
names=list(cfg)
def refs(m='funded'):return [core,v18,semi,old297,orig304]
def comparisons(m):return refs()
def pairwise(k):return [v18,orig304]
def near(k):return [q for q in names if q!=k and cfg[q]['kind']==cfg[k]['kind']]
def signals(c):
    z=read_json(signal.raw/'ledger.json')[c];s=z['sessions'].index(z['dates'][0])
    px=np.asarray(z['marks'])[:,:,0]
    ns=[63,126,252];vol=np.stack([signal.vol(n,px,s)for n in ns],axis=1)
    assert np.array_equal(vol[:-200],np.stack([signal.vol(n,px[:-200],s)for n in ns],1))
    v=vol[:,:,1]/vol.sum(2)
    with np.load(signal.out/(c+'.npz'))as f:
        assert f['dates'].tolist()==z['dates']
        np.testing.assert_array_equal(vol[:,2],f['vol'])
    with np.load(marginal.solo.out/(c+'.npz'))as f:
        assert f['dates'].tolist()==z['dates']
        sh=f['share']
    np.testing.assert_array_equal(sh,np.asarray(read_json(signal.sleeves/'ledger.json')[c]['shares']))
    return vol[:,2],v,sh
def prepare(tape=True,ready=False):
    global dates,ds,ctx,books,riskbook,clock,turn7,market,meta,volumes,control
    pre.prepare(False)
    dates=pre.dates;ds=pre.ds;ctx=pre.ctx;clock=pre.clock;turn7=pre.turn7
    meta=[q for q in read(pace.root/'metrics.csv')if q['key']in refs()]
    market=pre.market;volumes=pre.volumes;books={};riskbook={};control={}
    for c in cost:
        sig,votes,sh=signals(c)
        control[c]={h:None for h in ('normal','delay','thin','cross5')}
        books[c]={};riskbook[c]={}
        for k in refs()+names:
            b=k if k in pre.riskbook[c] else hi
            books[c][k]=pre.books[c][b]
            riskbook[c][k]=dict(pre.riskbook[c][b],inv=sig,days=dates,shares=sh,votes=votes,pace=cfg.get(k,pace.cfg.get(k)))
def boot(snapshot):
    globals().update(snapshot)
    global market
    market=inputs.cached()

def budget_bind(d,k,book,rb,ref,scenario,schedule=None,trace=False,venue=None,zero=False):
    allb={j:dict(v,scale=np.ones_like(v['scale']))if j in cfg or j in [old297,semi,orig304] else v for j,v in rb.items()}
    entry=rb[k];start=entry['days'].index(d.ds[0])
    for j in allb:
        if j in cfg:allb[j]['shares']=entry['shares'][start:start+len(d.ds)]
    cb,tr=guard.bind(d,k,book,allb,late=scenario=='delay',switch=schedule,trace=trace,venue=venue)
    state={'plan':k,'prior':0.}
    entry=rb[k];start=entry['days'].index(d.ds[0])
    assert entry['days'][start:start+len(d.ds)]==list(d.ds)
    def alloc(i,total,carry,prev_core,common):
        if schedule and i in schedule:state['plan']=schedule[i]
        room=sleeve.live_room(carry,prev_core,common,d.room[i])
        free=room<=1.e-10 and state['prior']<=1.e-10
        j=state['plan']
        # At inception only the prior mark is used, including native restarts.
        sig=entry['inv'][start+i-(i==0 and start>0)]
        w=sig[1]/sum(sig)
        gross=np.array([sum(abs(common[:4])),sum(abs(common[4:]))])
        inc=np.zeros(2)
        if free and not zero:
            if j==clear:inc[:]=.15
            if j in (crypto,semi):inc[int(j==semi)]=.15
            if j in (old297,orig304):inc=inv.allocation('lower',.15,w,gross)
            if j in cfg:
                p=cfg[j];r=entry['votes'][start+i-(i==0 and start>0)]
                if p['vote']:frac=np.mean((r>.5)+.5*(r==.5))
                elif p['kind']=='equal':frac=.5
                else:frac=float(w>.5)+.5*float(w==.5)
                inc=p['cap']*np.array([frac,1.-frac])
        if j in cfg or j in [old297,semi,orig304]:allb[j]['scale'][i]=1.+inc
        values=cb(i,total,carry,prev_core,common)
        row=alloc.last=cb.last
        if j in cfg or j in [old297,semi,orig304]:assert (row['reserve']<=1.e-10)==free
        row.update(clear=int(free),Cvol=sig[0],Vvol=sig[1],weight=w,requestC=inc[0],requestV=inc[1],grossC=gross[0],grossV=gross[1],
                   extraC=(1-row['reserve'])*gross[0]*(row['cratio']-1.),extraV=(1-row['reserve'])*gross[1]*(row['vratio']-1.))
        return values
    def observe(i,total,end,part):state['prior']=alloc.last['actual_usd']/end
    alloc.observe=observe
    return alloc,tr
def replay(c,k,m='funded',scenario='normal',schedule=None,trace=False,venue=None,zero=False):
    d=ctx[c,m]
    callback,extra=budget_bind(d,k,books[c],riskbook[c],control[c][scenario],scenario,schedule,trace,venue,zero)
    a=settled.replay(market,dates,*clock[c],d.fee,core,allocation=callback,full=trace,vols=volumes,delayed=scenario=='delay',stressmode=scenario)
    values=lambda n:np.array([q[n]for q in extra.rows])
    coreturn=np.add.reduceat(a['turn'],d.ix[:-1])
    third=values('turn');semi=(1.-values('reserve'))*values('vratio')*turn7[c]+values('resize')
    nav=a['nav'];y=SimpleNamespace(nav=nav,calendar=a['calendar'],turn=coreturn+semi+third,crypto_turn=coreturn,v7turn=semi,third_turn=third,
        gross=a['gross'],exp=np.r_[0.,values('actual_usd')/nav[1:]],reserve=np.r_[0.,values('reserve')],trace=extra.rows,source=a)
    return y
def metric(c,k,case,y):
    d=ctx[c,'funded'];t=dates;yr=(date.fromisoformat(t[-1])-date.fromisoformat(t[0])).days/365.25
    v=y.calendar;dd=max(1.-v/np.maximum.accumulate(v));dr=np.diff(v)/v[:-1]
    r=np.diff(y.nav)/y.nav[:-1];ref=np.diff(d.nav)/d.nav[:-1]
    a=gate.engine.nav_stats(y.nav,t)
    row=dict(cost=c,key=k,mode='funded',scenario=case,**a,calendar_dd=dd,calendar_calmar=a['cagr']/dd,**first.risk(v),
             total_turn=y.turn.sum()/yr,crypto_turn=y.crypto_turn.sum()/yr,v7turn=y.v7turn.sum()/yr,turn=y.third_turn.sum()/yr,
             mean=y.exp.mean(),gross=y.gross.mean(),reserve=y.reserve[1:].mean(),es95=-np.sort(dr)[:int(np.ceil(len(dr)*.05))].mean(),
             vs_z3=y.nav[-1]/d.nav[-1]-1,capture=sum(r[ref>0])/sum(ref[ref>0]),tail=np.mean(r[ref<=np.quantile(ref,.05)]),
             cuts=sum(q['clipped']>1.e-9 for q in y.trace),maxcap=max(q['clipped']for q in y.trace),max_error=y.source['error'],
             orders=len(y.source['orders']),fills=len(y.source['fills']),core_blocked=sum(t[2]<1 for t in y.source['events']))
    for name in ['cratio','vratio','margin_fraction']:row[name]=np.mean([q[name]for q in y.trace])
    crypto=[q for q in y.source['orders'] if q[2]<4]
    for name,t in [('all',crypto),('cut',[q for q in crypto if q[3]]),('flat',[q for q in crypto if q[3]and np.abs(clock[c][0][dates.index(q[0]),q[2]])<1.e-9])]:
        row[name+'_fills']=sum(q[6]*q[5]for q in t)/max(1.e-10,sum(abs(q[4])*q[5]for q in t))
    return row
def work(job):
    c,k,case=job;trace=case=='normal'and k in main+controls
    y=replay(c,k,scenario=case,trace=trace);r=metric(c,k,case,y)
    if trace:
        v=y.source;lo=np.array([q[-3:]for q in v['ledger']])
        costs=np.add.reduceat(lo,ctx[c,'funded'].ix[:-1],axis=0)
        for i,row in enumerate(y.trace):
            semi,third,principal,locked,asset=v['flows'][i]
            crypto=y.nav[i+1]-y.nav[i]-semi-third
            row.update(key=k,cost=c,nav=y.nav[i+1],gross=y.gross[i+1],principal=principal,core_net=crypto+semi,crypto_net=crypto,v7_net=semi,
              funding_paid=-costs[i,0],crypto_fee=-costs[i,1],crypto_notional=costs[i,2],v7_turn=y.v7turn[i],adj_v7_fee=row['resize']*row['equity']*u.COST[c])
            assert abs(principal+locked-row['equity'])<1.e-6
            assert abs(crypto+semi+third+y.nav[i]-row['nav'])<1.e-6
        r.update(crypto_fee=sum(-costs[:,1]/y.nav[:-1])/first_year(),third_fee=y.third_turn.sum()*u.COST[c]/first_year(),
          adj_v7_fee=sum(z0['resize'] for z0 in y.trace)*u.COST[c]/first_year())
    if case!='normal':return r,None,None
    return r,[y.nav,y.calendar,y.gross,y.exp,y.reserve,y.turn],y.trace if trace else None
def first_year():return (date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days/365.25
def protocol():
    p=read_json(pre.root/'protocol.json')
    assert official18.verify()['strategy']==Q
    for n,h in read_json(inputs.out/'results.json')['results']['cache'].items():assert digest(inputs.raw/n)==h
    for n,h in read_json(source.out/'protocol.json')['data_visibility']['code'].items():assert digest(Path(__file__).with_name(n))==h
    ev={q.name:verify(q)for q in [pace.root,pace.audit,pace.native,pre.root,relay.root,signal.out,signal.raw,signal.sleeves,inputs.out,panel.out,inv.root,marginal.solo.out]}
    support=[]
    for c in cost:
        base0=[z for z in read(pace.root/f'funded_{c}_ledger.csv')if z['key']==orig304]
        live=np.array([q['clear']=='1'for q in base0])
        _,v,sh=signals(c);w=abs(clock[c][0][:-1])
        checks=[(str(h),v[:-1,i]>.5)for i,h in enumerate([63,126,252])]
        checks+=[('leverageC',w[:,:4].sum(1)>sh[:-1,0]),('leverageV',w[:,4:].sum(1)>sh[:-1,1]),('disagree',(v[:-1]>.5).any(1)&(v[:-1]<.5).any(1))]
        for label,mask in checks:
            for side in (True,False):support.append(dict(cost=c,label=label,side=side,**source.spans(dates,live&(mask==side))))
    p.update(strategy_id='Z8.351-354',strategy_version='0.1.0',baseline=orig304,controls=refs(),variants=cfg,
        parameters=dict(primary=main,neighbors={k:near(k)for k in main},events=groups('funded'),coverage=support,
        rules='保持原304日线决策、执行、三仓与名义限速。每次增强只在第三仓无库存且无新空间时申请，单仓倍率每日加5点、减10点，两仓正向新增目标名义合计不超5%权益。351把15个倍率点等分为三份，按截至已完成收盘的63、126、252对原子策略净收益标准差各选较低者。352保留252日，额外名义最多为所在仓当前基础本金的15%，限制基础杠杆的二次放大。353合用。354删除波动排名，两仓等分倍率。基础目标为零的额度不转投。12%和18%仅为邻域。开账用前一共同收盘预热。避免持续上涨过度集中，风险是错失长趋势。所有候选均为已见历史追加。',
        tests='逐一对比195及304。原事件划分保持，另合并相邻第5和第6段并联合撤回贡献最高三段。逐年切回304；四类资产替换及全换；原生合约四本金；等名义、现金、交易成本、延迟、流动性、邻域、DSR、PBO和时序选择。检查已见样本尾部及独立前瞻条件，不按本轮表现重选参数。'),
        scoring='先检查对195贡献分散与全部原稳健门槛。必须两档相对304的共同收盘Calmar也提高、剔除自身最优段后仍改善。选择指标为双成本较低共同收盘Calmar；不因降低集中度放宽原收益风险门槛。对195年化增20点且自然日回撤不升，或回撤降5点且年化不降。未过只作研究。',
        data_visibility=dict(parent=ev,code={q.name:digest(q)for q in map(Path,[__file__,settled.__file__,pace.__file__,pre.__file__,guard.__file__,inv.__file__,quotes.__file__,relay.__file__,signal.__file__])},v18=digest(official18.RECORD)))
    return p
def run():
    prepare()
    root.mkdir(exist_ok=True)
    with u.r.catalog_lock(root):
        freeze(root,protocol())
        for c in cost:
            with np.load(pace.root/f'funded_{c}.npz')as z:
                for k,t in [(v18,replay(c,main[0],zero=True)),(orig304,replay(c,orig304))]:
                    j=z['keys'].tolist().index(k)
                    for field,y in [('nav',t.nav),('gross',t.gross),('cal',t.calendar),('turn',t.turn),('reserve',t.reserve)]:np.testing.assert_array_equal(y,z[field][:,j])
            print(c,'195 304 exact',flush=True)
        jobs=[(c,k,s)for c in cost for k in names for s in (['normal','delay','thin','cross5']if k in main else ['normal'])]
        snapshot={n:globals()[n]for n in ['dates','ds','ctx','clock','turn7','books','riskbook','volumes','control']}
        with ProcessPoolExecutor(4,initializer=boot,initargs=(snapshot,))as pool:
            results=[]
            for j,r in enumerate(pool.map(work,jobs)):
                results.append(r)
                if j%8==0:print(j,flush=True)
        for c in cost:
            with np.load(pace.root/f'funded_{c}.npz')as z:
                parties=[(k,[z[a][:,z['keys'].tolist().index(k)]for a in ['nav','cal','gross','exp','reserve','turn']])for k in refs()]
            parties.extend((r['key'],v)for r,v,l in results if v is not None and r['cost']==c)
            store(root/f'funded_{c}.npz',keys=[k for k,v in parties],**{t:np.column_stack([v[j]for k,v in parties])for j,t in enumerate(['nav','cal','gross','exp','reserve','turn'])})
            rowsave(root,f'funded_{c}_ledger.csv',[q for r,v,l in results if l and r['cost']==c for q in l])
        rowsave(root,'metrics.csv',meta+[r for r,v,l in results])
        finish(root,dict(jobs=len(jobs),verified=refs(),new=names))
        print(verify(root))
if __name__=='__main__':run()



