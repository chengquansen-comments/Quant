"""SV37-39 three-account reductions and predeclared joint performance hurdle."""
from pathlib import Path
import sys
H37=Path(__file__).resolve().parent
P33=H37.with_name('z8-sv33-20261228')
sys.path.insert(0,str(P33))
from replay33_r3 import *
import replay33_r3 as prev
import core37
home37=R/'z8-sv37_20261228'
inside=home37/'inside';portfolio=home37/'portfolio'
three=prev.ref;ref=prev.E
def tag(n):return version(38,n)
K=tag('half');A=version(37,'half');L=tag('ratio');T=version(39,'middle')
near=[tag(v)for v in ('up140','up160','cut60','cut40','gross85','gross95')]
def design(mode='cut',gear='standard',up=1.5,down=.50,gross=.90,n=5,line=1.):
    removed,added=core37.inventory(mode,gear)
    return dict(mode=mode,gear=gear,up=up,down=down,gross=gross,n=n,line=line,removed=removed,added=added,net=25-len(removed)+len(added))
rules={ref:design('original','original',1.25,.75), K:design(),A:design(up=1.25,down=.75),
  L:design(gear='ratio'),T:design('middle'),
  near[0]:design(up=1.40),near[1]:design(up=1.60),near[2]:design(down=.6),near[3]:design(down=.4),
  near[4]:design(gross=.85),near[5]:design(gross=.95),
  tag('upOnly'):design(down=.75),tag('downOnly'):design(up=1.25),
  tag('ratio3'):design(gear='ratio',n=3),tag('ratio10'):design(gear='ratio',n=10),
  tag('ratioSlow'):design(gear='ratio',n=21),tag('ratioLow'):design(gear='ratio',line=.75),
  tag('ratioHigh'):design(gear='ratio',line=1.25),tag('wider'):design(up=1.5,gross=.8),
  tag('cautious'):design(up=1.4,gross=.80,down=.6),
  tag('bearCash'):design('cash'),tag('macro'):design('macro'),tag('bare'):design('bare'),
  version(37,'inner'):design('cut','original',1.25,.75),
  version(37,'outer'):design('original','standard',1.25,.75),
  version(37,'restore'):design('trim','original',1.25,.75),
  version(39,'gentle'):design('trim'),version(39,'middleRatio'):design('middle','ratio'),
  version(39,'keepCore'):design('original'),version(39,'skinny'):design('skinny')}
keys=list(rules)
poolkeys=[ref,K,A,L,*near]
controls=[ref,earth,v7]
scenes=['delay','partial','stale','half','feedLag','early','SOXX','SMH']
def protocol():
    p=load(prev.inside/'protocol.json')
    references={k:hashes(d)for k,d in [('sv33',prev.inside),('account33',prev.portfolio),('sv31',old.run),('account31',old.home/'combined')]}
    assert references['sv33']=='055c0b5c7560bee71ec6b0c694df6e9ecd439a479354da53a59ed4f3d8f0fcaf'
    assert references['account33']=='b2f16aff33277966e79e55e90a6bdc04ad63815d6ffd6ce4300fd40fb5ed3ced'
    assert digest(mod.cache/'receipt.json')==p['data_visibility']['cache']
    src=[Path(__file__),Path(core37.__file__),H37/'support37.py',P33/'core33.py',P33/'replay33_r3.py',P31/'core31.py',P31/'replay31.py',P25/'lean.py',Path(eng.__file__)]
    return dict(strategy_id='Z8.SV37-39',strategy_version='0.1.0',baseline=ref,controls=controls,variants=rules,
       capital=p['capital'],costs=p['costs'],windows=p['windows'],
       parameters=dict(primary=K,secondary=A,family=keys,selection=poolkeys,neighbors=near,events=events,cases=scenes,inventory=core37.LABELS,
        hurdle=dict(net_max=12,relative_gain=.20,dd_ratio=.95,alternative_dd_points=.05),
        premise='保留三账户30/30/40及预警。弱区只防守，删多层择时、专用恢复和重复仓位调整。外层仅在已有进攻许可下提高请求，已有日线减档时留出更大缓冲。单测删减、增档、降档、合并效果。ratio改由归一化行业跌幅减档。若收益靠名义扩张、回撤迁移或单一事件则不成立。',
        support='见support37。原主成本1.25倍有165日43次起点，0.75倍74日16次起点，2倍仅13日3次起点。总名义0.8/0.9以上486/350日，5期跌幅低于负一倍平方和根167日，间距21日38组。删除属于研究反证，不认定低频保护无用。',
        scoring='SV38-half预定主版。主压独立和三仓分别检验净终值+20%、最大回撤相对降低5%及另列下降5个百分点。另列总收益率和年化。按25项主动决策清单扣除实际停止的功能并加回新设功能，保留≤12项。其他均探索；按主压独立与组合最小目标达成度比较，不以此晋级。'),
       data_visibility=dict(parent='a62cafa38f8f99d1ccf7c513b2a38876e1389f25',parents=references,code={f.name:digest(f)for f in src},cache=p['data_visibility']['cache']),
       execution='三个账户不变，保留原组合硬约束、旧仓、保护时刻、复利、限价、170%开盘上限。主窗2021-10-06到2026-12-10。只用共同收盘信号，下一窗口执行。early从2017起。delay额外推迟外层资金信号一日及土金修正。partial及stale首窗减半与未成，half申请减半，feedLag上个周末预测，单尺替换只针对附加行业观察。与同情景对照。原无保护比例的标的不得直接外推入组合。',
       scoring='全族6/8块PBO≤20%、DSR≥95%，126/252首尾≥60%，最大与前三正段占比30%/60%，邻域≥70%，主版做13组、逐年及双成本前三切回，等名义与延迟，631期后每126期按双成本较低Calmar重选，扩展与滚动504期。主要结论按严格联合达标，不自动晋级。')

def vector(policy):
    src=inspect.getsource(core33.decisions)
    i=src.index("        if (previous=='TOP'")
    j=src.index('        cold=0',i)
    lifted=''.join('    '+row+'\n' for row in src[i:j].splitlines())
    src=src[:i]+"""        if selected(d)['mode'] in ('cut','cash','macro','bare'):
            state,target,size=core37.direction(r,symbol,weak,previous,age,selected(d)['mode'])
        else:
"""+lifted+src[j:]
    ctx=dict(core37=core37,selected=policy)
    exec(compile(src,'<three-account reduction>','exec'),ctx)
    return ctx['decisions']

@lru_cache(None)
def ratio_inputs(n,source):
    ds,px=parent.mod_source()
    x=px.mean(1)if source=='both'else px[:,int(source=='SMH')]
    delta=np.diff(x)
    return {ds[i]:(x[i]-x[i-n])/max(1.e-15,np.sqrt(np.dot(delta[i-n:i],delta[i-n:i])))for i in range(n,len(ds))}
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
            if r['gear']=='ratio':
                strength=ratio_inputs(r['n'],case if case in ('SOXX','SMH')else 'both').get(when,0.)
                muted=strength<=-r['line']
            enable=bull and not risk and active and permit and exposure>=r['gross']
            val[d]=core37.gear(muted,enable,exposure,r['up'],r['down'])
    return val
def boot37():
    global stock
    prev.boot()
    stock={}
def runone(job):
    c,k,t,plan=job
    plan=plan or {};start='2017-01-03' if t=='early'else main_day
    def selection(day):return rules[plan.get(day,k) if day>=start else ref]
    def mode(day):
        typ=selection(day)['mode']
        if typ=='original':return ()
        opts=['noRegimeRestore','noShallow']
        if typ in ('middle','skinny'):opts.append('noSahm')
        if typ=='skinny':opts.append('noAge')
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
    with ProcessPoolExecutor(int(os.environ.get('SV37_WORKERS','2')),initializer=boot37)as pool:
        batch([(c,k,'normal',None)for c in costs for k in keys])
        with np.load(prev.inside/'paths.npz')as ar:
            for c in costs:
                i=lookup[c,ref,'normal']
                for fld in ('x','exp','levels','flow'):np.testing.assert_array_equal(data[c,ref,'normal'][fld],ar[i+fld])
        print('baseline verified',flush=True)
        jobs=[(c,k,t,None)for c in costs for k in (ref,K,A,L,T) for t in scenes]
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
