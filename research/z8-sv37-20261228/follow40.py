"""SV40. Explicit exploratory heat / fixed-budget tests after SV37-39, no new peaks in leverage."""
import replay37 as first_round
from replay37 import *
inside=home37/'follow';portfolio=home37/'linked'
def tag(n):return version(40,n)
K=tag('heat');A=tag('plain');L=tag('trim');T=tag('deep')
near=[tag(v)for v in ('fast','slow','lower','higher','soft','firm')]
def heat(mode='cut',n=5,line=1.,down=.75,up=1.25):
    r=design(mode,'ratio',up,down,n=n,line=line)
    r.update(gear='heat',added=['归一化涨幅减档'])
    if up==1.:
        r['removed'].append(23);r['removed'].sort();r['net']-=1
    return r
def plain(mode):
    d=design('cut' if mode=='deep'else mode,'standard',1.,1.)
    d['mode']=mode
    if mode=='deep':
        d['removed']=[5,7,8,9,10,15,16,19,20,24,25]
    d['removed']=sorted(d['removed']+[22,23]);d['net']=25-len(d['removed'])
    d['gear']='fixed'
    return d
rules={ref:first_round.rules[ref],K:heat(),A:plain('cut'),L:heat('trim'),T:plain('deep'),
       near[0]:heat(n=3),near[1]:heat(n=10),near[2]:heat(line=.75),near[3]:heat(line=1.25),
       near[4]:heat(down=.85),near[5]:heat(down=.65),tag('noBoost'):heat(up=1.),
       tag('middle'):heat('middle'),tag('noGear'):plain('middle'),tag('trimFixed'):plain('trim')}
keys=list(rules);poolkeys=[ref,K,A,*near]
def protocol():
    p=load(first_round.inside/'protocol.json')
    p.update(strategy_id='Z8.SV40',variants=rules)
    p['data_visibility'].update(prior=hashes(first_round.inside),follow=digest(Path(__file__)))
    p['parameters'].update(primary=K,secondary=A,family=keys,selection=poolkeys,neighbors=near,
        premise='已见前轮独立仓。保留普通进攻上限1.25，以快速上涨收仓替代破位减档，检验能否减少急涨后的回吐。反例为持续上涨时踏空或下跌时缺保护。另全面撤除外层择时，测试保留15%和深跌两档、只删浅跌二次复核及20日反弹进攻的替代。固定倍率仍受开盘硬上限约束。',
        support='support37原双尺等权对数价。5日累计涨幅/日变动平方和根≥1为299日，101次起点，间距≥21日49组，另一侧1001日61组。0.75和1.25以上为422日50组、213日43组。3与10期≥1有53与43组。',
        scoring='后验SV40-heat，原联合门槛不变。仅K做全套撤回与执行压力，A同场景对照。其余正常情景反证。')
    return p
def boot37():
    global stock
    prev.boot()
    stock={}
def setgear(bundle,market,short,long,ss,ll,overlays,selection,case):
    cut,low=overlays
    val={}
    for i,d in enumerate(a.history):
        r=selection(d)
        when=a.history[i-1] if case=='delay'and i and d>=(main_day if case!='early'else first)else d
        states=[short['native_status'][g][when]for g in ss]
        risk=any(s['weather']or s['trend']or s['ml']or(s['pending']and s['pending']['quantity']<0)for s in states)
        bull=bundle['signals'][when]['SOXX']['bull']
        active=all(long['new_long'][g]['ledger'][when]['state']in ('NORMAL','ATTACK')for g in ll)
        permit=all(s['close_new_allowed']for s in states)
        exposure=market[when]['gross_close']/market[when]['nav']
        if r['gear']=='original':
            val[d]=core31.gear(when in cut,when in low,bull,risk,active,permit,exposure)
        else:
            muted=when in cut
            if r['gear']=='fixed':
                val[d]=1.;continue
            if r['gear']=='heat':
                strength=ratio_inputs(r['n'],case if case in ('SOXX','SMH')else 'both').get(when,0.)
                muted=strength>=r['line']
            enable=bull and not risk and active and permit and exposure>=r['gross']
            val[d]=core37.gear(muted,enable,exposure,r['up'],r['down'])
    return val
def runone(job):
    c,k,t,plan=job
    plan=plan or {};start='2017-01-03' if t=='early'else main_day
    def selection(day):return rules[plan.get(day,k) if day>=start else ref]
    def mode(day):
        typ=selection(day)['mode']
        if typ=='original':return ()
        opts=['noRegimeRestore','noShallow']
        if typ in ('middle','skinny'):opts.append('noSahm')
        if typ=='deep':opts.extend(['noSahm','noAbove20','noAge'])
        return opts
    def adapt(fn,policy,trace):
        model=fn.__globals__['model']
        def foundation(config,signals,cal,ends):return core33.relative_gate(config,signals,ends,policy)
        def risk(action,forecasts,gated,ends,days):
            signals={day:{'base_restore_allowed':x['base_restore_allowed']and selection(day)['mode']=='original'}for day,x in gated.items()}
            return core33.risk_adapter(breadth_controls.controller,action,forecasts,signals,ends,days,policy,trace)
        w=NS(foundation_controller=foundation,ml_controller=risk)
        return bind(fn,model=NS(v2=lean.select(model.v2,weather_policy=w),short_replay=model.short_replay))
    def policy(cost,orig,case):
        obj=old.policy(cost,orig,case);off=Lean(cost,V,case,None);raw=obj.short
        def short(g,d,*args,**kw):
            return (raw if selection(d)['mode'] in ('original','trim')else off.short)(g,d,*args,**kw)
        obj.short=short
        return obj
    b=a.bundle
    if t=='feedLag':
        delayed={};last=None
        for d in [x['date']for x in b['bars']]:
            if d not in b['ends']:continue
            if last is not None:delayed[d]=last
            if d in b['forecasts']:last=b['forecasts'][d]
        b=dict(b,forecasts=delayed)
    case=t if t in ('delay','half','partial','stale','SMH','SOXX')else 'normal'
    sig=(c,rules[k]['mode'],start,case,t=='feedLag')
    if not plan and sig in stock:
        frozen,layout=stock[sig]
        _,union,market,orders,_,short,long=frozen
    else:
        signals,targets,fields=prev.compiled
        desired=vector(selection)('SMH',signals,mode)
        cfg=dict(prev.shared,mode=mode,trace=[],decision=lambda symbol,sigs:desired)
        sample,layout=bind(prev.execute,a=NS(bundle=b),policy=policy,change_short=adapt)(c,O,case,cfg,None)
        _,union,market,orders,_,short,long=sample
        if not plan:
            if len(stock)>=2:stock.pop(next(iter(stock)))
            stock[sig]=(sample,layout)
    tariff=eng.v5.v4.PARAMETERS['costs'][c]
    levels=setgear(b,market,short,long,('SOXX','SMH'),('SMH',),prev.shared['overlays'],selection,t)
    book=eng.frequency.outer_path(eng.RULE)(b['sample'],market,levels,gross_cap=1.7,trade_fee=tariff['external_trade_fee'],borrow_rate=tariff['external_borrow'])
    sample=(book,union,market,orders,levels,short,long)
    z=old.extract(sample,layout)
    z['turn']=np.array([abs(book['ledger'][i]['units']-book['ledger'][i-1]['units'])*market[d]['gross_post_open']/book['ledger'][i-1]['nav']for i,d in enumerate(a.history)if i])
    z['orders']=len(orders);z['layout']=len(layout)
    assert len(layout)==3
    return z
def safe37(job):
    try:return runone(job)
    except AssertionError as err:
        if 'LIMIT_SHORT_'not in str(err):raise
        return dict(failure=str(err))

def replay():
    home37.mkdir(exist_ok=True)
    freeze(inside,protocol())
    stamp=digest(inside/'protocol.json')
    print('frozen',stamp,flush=True)
    data={};meta=[];folds=[];losses=[];arr={}
    (inside/'parts').mkdir(exist_ok=True)
    def add(job,z):
        c,k,t,plan=job
        if 'failure'in z:
            print('failed',job[:3],z,flush=True)
            losses.append(dict(cost=c,key=k,case=t,**z));return
        assert (c,k,t)not in data
        data[c,k,t]=z
        i=len(meta)
        meta.append(dict(i=i,cost=c,key=k,case=t,schedule=plan or {}))
        if i%10==0:print(i,c,k,t,flush=True)
        npstore(inside/'parts',str(i),stamp=stamp,meta=json.dumps(meta[-1]),**z)
    with np.load(prev.inside/'paths.npz')as ar:
        arr['dates']=ar['dates']
        idx=load(prev.inside/'index.json')
        lookup={(q['cost'],q['key'],q['case']):str(q['i'])+'_'for q in idx}
        for c in costs:
            for b in (earth,v7):
                for t in old.scenarios:
                    i=lookup[c,b,t]
                    add((c,b,t,None),{f:ar[i+f]for f in ('x','exp','flow','levels')})
    ds=arr['dates'][-1301:].tolist()
    def batch(jobs):
        for job,z in zip(jobs,pool.map(safe37,jobs)):add(job,z)
    def nav(c,k):return data[c,k,'normal']['x'][-1301:,0]
    with ProcessPoolExecutor(int(os.environ.get('SV40_WORKERS','1')),initializer=boot37)as pool:
        batch([(c,k,'normal',None)for c in costs for k in keys])
        with np.load(prev.inside/'paths.npz')as ar:
            for c in costs:
                i=lookup[c,ref,'normal']
                for fld in ('x','exp','levels','flow'):np.testing.assert_array_equal(data[c,ref,'normal'][fld],ar[i+fld])
        print('baseline verified',flush=True)
        jobs=[(c,k,t,None)for c in costs for k in (ref,K,A) for t in scenes]
        for c in costs:
            for i,(l,h0) in enumerate(events):jobs.append((c,K,'omit'+str(i),dict.fromkeys(ds[l:h0],ref)))
            for y in sorted(set(d[:4] for d in ds[:-1])):jobs.append((c,K,'year'+y,dict.fromkeys([d for d in ds[:-1] if d[:4]==y],ref)))
            for cc in costs:
                v=np.log(nav(cc,K)/nav(cc,ref));inc=[v[j]-v[i]for i,j in events]
                best=sorted([i for i,u in enumerate(inc)if u>1.e-10],key=lambda i:-inc[i])[:3]
                jobs.append((c,K,'remove3_'+cc,dict.fromkeys([day for i in best for day in ds[events[i][0]:events[i][1]]],ref)))
        for size in (0,504):
            schedule=dict.fromkeys(ds[:631],ref)
            for i in range(631,len(ds)-1,126):
                stop=min(i+126,len(ds)-1);l=max(126,i-1-size)if size else 126
                scores={k:min(gate.engine.nav_stats(nav(c,k)[l:i],ds[l:i])['calmar']for c in costs)for k in poolkeys}
                k=max(scores,key=scores.get);schedule.update(dict.fromkeys(ds[i:stop],k))
                folds.append(dict(size=size,train_start=ds[l],train_end=ds[i-1],start=ds[i],end=ds[stop],key=k,score=scores[k]))
            for c in costs:jobs.append((c,K,'walk'+str(size),schedule))
        batch(jobs)
    for i,q in enumerate(meta):
        for n,z in data[q['cost'],q['key'],q['case']].items():arr[str(i)+'_'+n]=z
    write_frozen(inside/'rejected.json',losses)
    npstore(inside,'paths',**arr);write_frozen(inside/'index.json',meta);save(inside,'folds',folds)
    seal_sv.finish(inside,dict(paths=len(meta),primary=K,orders=False,promotion=False,independent_forward=0))
if __name__=='__main__':
    try:replay()
    except Exception as exc:
        if (inside/'protocol.json').exists()and not (inside/'failed_run.json').exists():
            write_frozen(inside/'failed_run.json',dict(protocol_sha256=digest(inside/'protocol.json'),error=str(exc)[:340]))
        raise
