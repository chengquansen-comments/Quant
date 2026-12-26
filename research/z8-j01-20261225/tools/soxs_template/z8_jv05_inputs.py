"""JV05-12: asymmetric capital and exposure clocks. Frozen research-only replay."""
from .z8_jv_inputs import *
from . import z8_jv_inputs as source,z8_jv_run as earlier,z8_jv_audit as history
from concurrent.futures import ProcessPoolExecutor
inp=root.with_name('z8-jv05-input_20261226')
runpath=root.with_name('z8-jv05-12_20261226')
checks=root.with_name('z8-jv12-audit_20261226')
nativepath=root.with_name('z8-jv12-native_20261226')
assessment=root.with_name('z8-jv12-summary_20261226')
up=source.primary[1]
controls=[j1,up];primary=[];specs={};neighbors={}
# capital lookback, short and long downside lookbacks, installment spacing, V7 short lookback
design=[(126,21,252,0,0),(252,10,252,0,0),(252,42,252,0,0),(252,21,252,5,0),
        (126,21,252,5,0),(252,10,126,5,0),(252,21,252,5,21),(252,10,252,5,0)]
for j,par in enumerate(design,5):
    axis,values={5:(0,[105,147]),6:(1,[8,12]),7:(1,[35,49]),8:(3,[3,7]),9:(0,[105,147]),10:(2,[105,147]),11:(4,[16,26]),12:(1,[8,12])}[j]
    keys=[]
    for tag,x in zip(['main','lo','hi'],[par[axis]]+values):
        p=list(par);p[axis]=x
        k=f'Z8.JV{j:02d}-{tag}@0.1.0';keys.append(k);specs[k]=tuple(p)
    primary.append(keys[0]);neighbors[keys[0]]=keys[1:]
new=list(specs);allkeys=controls+new;probe=controls+primary;focus=primary[3]
def allocation(c,raw,n,spacing,forced=None):
    M=np.asarray(raw['marks']);px=M[:,:,0];ds=raw['dates'];days=raw['sessions'];start=days.index(ds[0])
    assert start>=253 and ds==days[start:] and all(date.fromisoformat(d).weekday()<5 for d in days)
    r=px[1:]/px[:-1]-1
    u=risk(np.lib.stride_tricks.sliding_window_view(r,n,axis=0),'up',100)
    target=np.clip(u[start-n:,1]/u[start-n:].sum(1),.35,.65)
    opening=risk(r[start-253:start-1].T,'up',100)
    target[0]=np.clip(opening[1]/opening.sum(),.35,.65)
    reviews=au.engine.clocks(days)[start:]
    nav=[];sh=[];events=[];check=[];cycle=None;order=None
    units=au.x.Z1.SEED*np.array([target[0],1.-target[0]])/px[start]
    for i,d in enumerate(ds):
        price=px[start+i];v=units*price;share=v[0]/v.sum()
        if order is not None:
            t,step,sign,goal=order;order=None
            weight=(.25,.5,1.)[step]if spacing else 1.
            delta=goal-share
            ok=not spacing or sign*delta>0.
            if ok:
                planned=share+weight*delta
                a,e,fee,amount=au.engine.settle(v,[planned,1.-planned],M[start+i,:,1],au.x.Z1.FEES[c])
                v=np.array([a,e]);units=v/price
            else:
                fee=amount=0.;planned=share;cycle=None
            events.append(dict(cost=c,look=n,gap=spacing,signal=ds[t],confirm=ds[i-1],day=d,step=step+1,goal=goal,prior=share,actual=planned,
                moved=abs(planned-share),turn=amount/(price@units+fee),fee=fee,executed=int(ok)))
        nav.append(v.sum());sh.append(v[0]/v.sum())
        if cycle is not None:
            t,step,sign=cycle
            if i==t+step*spacing:
                goal=min(target[t],target[i])if sign>0 else max(target[t],target[i])
                if sign*(goal-sh[-1])>0:
                    order=(t,step,sign,goal)
                    cycle=(t,step+1,sign)if step<2 else None
                else:
                    cycle=None
                    events.append(dict(cost=c,look=n,gap=spacing,signal=ds[t],confirm=d,day='',step=step+1,goal=goal,prior=sh[-1],actual=sh[-1],moved=0.,turn=0.,fee=0.,executed=0))
        if i>0 and '2month'in reviews[i]:
            assert cycle is None and order is None
            gap=target[i]-sh[-1]
            check.append(dict(cost=c,look=n,gap=spacing,day=d,actual=sh[-1],target=target[i],distance=abs(gap),trigger=int(abs(gap)>.25+1.e-12)))
            if (abs(gap)>.25+1.e-12 if forced is None else d in forced):
                order=(i,0,np.sign(gap),target[i])
                if spacing:cycle=(i,1,np.sign(gap))
    return dict(share=np.column_stack((sh,1.-np.array(sh))),nav=np.array(nav),target=target,events=events,check=check)
def response(raw,short,long,j):
    m=np.array(raw['marks'])[:,j,0];r=np.diff(np.log(m));start=len(m)-len(raw['dates'])
    def down(n):return np.sqrt(np.mean(np.minimum(np.lib.stride_tricks.sliding_window_view(r,n)[start-n:],0.)**2,axis=1))
    a=down(long);b=down(short)
    score=np.clip(2*(a-b)/np.maximum(a+b,1.e-12),-1.,1.)
    cur=0.;series=[]
    for v in score:
        series.append(min(1+cur,1.2 if j==0 else 1.))
        cur+=np.clip((.6*v if j==0 else min(0.,.6*v))-cur,-.05,.05)
    return score,np.array(series)
attr=['Z8.JV08-fixed-calendar@0.1.0','Z8.JV08-calendar-only@0.1.0']
def build(c,raw,s,a,short,long):
    z=dict(s,base=a['nav'].tolist(),shares=a['share'].tolist())
    panel=read_json(b.d.inp.PANEL)
    args,_=b.make3(c,dict(panel=z,book=raw,goals=read_json(b.g.p.INPUT/(c+'.json')),signal={}),panel)
    scores=args[0][2]
    score,series=response(raw,short,long,0)
    if (short,long)==(21,252):np.testing.assert_allclose(scores[:,0,0],score,atol=1.e-12)
    scores[:,0,0]=score
    sig=read_json(b.qa.src.align.SIGNAL)[c]
    src=inspect.getsource(b.f.plan)
    line="return w,np.asarray(b['returns'])[:,1]*np.asarray(b['shares'])[:-1,1]*mult"
    assert src.count(line)==1
    ns=dict(vars(b.f));exec(src.replace(line,"factor=np.asarray(b['shares'])[:,0:1]*mult*now[:,None]*(1+tilt[:,:4])*scale[:,:4]\n    "+line+",factor,now"),ns)
    plan,semi,factor,actual=ns['plan'](args,c,sig,panel,(1,1,1,20),None)
    np.testing.assert_allclose(actual,series,atol=1.e-12)
    return plan,semi,factor,series
def prepare_worker(snapshot):
    boot(snapshot)
    global cache
    cache={}
def generate(task):
    c,n,short,long,spacing,k=task
    if c not in cache:
        raw,s=assets(c)
        F,A,P,R,_=st.pct.events0.load(c)
        with np.load(source.inp/(c+'.npz'))as z:
            base={name:z[name][0]for name in ('turn','inv','votes','share')}
        cache[c]=raw,s,F,A,P,R,base
    raw,s,F,A,P,R,base=cache[c]
    forced=None
    if k in attr:
        reference=allocation(c,raw,n,0 if k==attr[0] else 5)
        forced={e['signal']for e in reference['events']}
    a=allocation(c,raw,n,spacing,forced)
    plan,semi,fact,series=build(c,raw,s,a,short,long)
    rem,ref=room(c,s['dates'],plan,semi)
    w=post(c,F,A,P,R,{},plan,fact,None)
    out=dict(share=a['share'],target=a['target'],semi=semi,turn=base['turn']*a['share'][:-1,1]/base['share'][:-1,1],
             inv=base['inv'],votes=base['votes'],room=rem,reference=ref,dyn25=w,crypto=series)
    return out,a['events'],a['check']
def protocol():
    p=read_json(prev54.runpath/'protocol.json')
    assert registration.configuration()['strategy']==j1
    for f,h in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==h
    for f,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/f)==h
    ev=st.pct.events0
    assert digest(ev.d/'prices.json')==read_json(ev.source.out/'protocol.json')['data_visibility']['files']['prices.json']
    sources={q.name:verified(q)for q in [prev54.runpath,prev54.checks,root,home]}
    sources.update({q.name:verify(q)for q in [ev.source.out,du.signal.raw,du.signal.sleeves]})
    sources.update({q.name:verified(q)for q in [source.inp,earlier.runpath,earlier.nativepath,history.checks]})
    support=[]
    for c in cost:
        raw,s=assets(c)
        for n,gap in sorted({p[::3]for p in specs.values()}):
            a=allocation(c,raw,n,gap)
            if n==252 and gap==0:
                np.testing.assert_allclose(a['share'],capital(c,raw,s,'up',100)['share'],atol=1.e-12)
            for tag,l,h in spans:
                days=a['check']
                obs=[q for q in days if s['dates'][l]<=q['day']<s['dates'][h]]
                support.append(dict(cost=c,phase=tag,n=n,gap=gap,reviews=len(obs),triggers=[q['day']for q in obs if q['trigger']],
                    both={str(t):[int(sum(q['distance']<=t for q in obs)),int(sum(q['distance']>t for q in obs))]for t in [.20,.25,.30]}))
    p.update(strategy_id='Z8.JV05-12-inputs',baseline=j1,controls=controls,variants=specs,capital=size,
        parameters=dict(focus=focus,primary=primary,neighbors=neighbors,support=support,events=groups(),conditions=cases34,limits=gate.LIMITS,family=103,trial_sensitivity=2704,split=982,attribution=attr,
          tuple='资本倒上行期数，加密下行短期、长期，分步间隔（0原样一次），V7下行短期（0不动）',
          rules='首个目标统一前一收盘252期预热。奇数月首个共同收盘严格偏离25点后下一共同收盘归位。分步先走剩余差距的25%，再走剩余的50%，最后归至仍允许目标。每隔指定共同期按当天更新目标与原目标中较保守者确认，下一收盘实施。反向或已到位取消未走部分。分步依据实际当期漂移后的本金，原仓未成交仍占用。J01、JV01上行及单次对照保留原调拨。配额35%至65%夹限，非持有期限制。JV08另以JV01日期分步、以自身日期一次调完，仅事后归因，不入选。'),
        execution='纽约共同收盘，252期配对预热，周末休市收益并入下一期，无周末独立样本。配额用正简单收益全窗均方根倒数，下行用两侧自身子仓日对数净收益负部全窗均方根。沿用加密每期5点、0.4至1.2实际限幅及一拍滞后。JV11另在V7按相同公式限至0.4至1，无额外借用。保留三币标准月系数、351标准投票、314、355、345。7.5万固定成交规模，10万连续复利，主压单边10/30bp，分钟只判成交，V7长窗日净损益，第三仓历史开盘代理。无实盘。',
        scoring='预设JV08为主检验。分步降低单日误配，短窗下行控制损失，若成本、错失反弹、单次调拨或收益集中抵消改善则否。双成本较低共同Calmar，主审计相对J01，另对JV01上行复核收益风险、事件、首尾分窗和同敞口、延迟。逐一和前三撤回、逐年、5个第三仓替换、半成交、薄成交、穿价、旧仓受阻、原生。扩展与504滚动自631隔一日每126期重选，6/8块PBO和DSR，完整z2-robustness@1.0.0。原年化增20点且回撤不增或回撤降5点且年化不降。无稀疏豁免，不满足独立前瞻不晋级。库存连续，切换为各自已知目标流。',
        data_visibility=dict(sources=sources,code={Path(q.__file__).name:digest(Path(q.__file__))for q in [source,earlier,au.engine,b,b.f,st.pct.rule,st.pct.calc,bt.br,du]},script=digest(Path(__file__))))
    return p
def run():
    inp.mkdir(exist_ok=True);freeze(inp,protocol());print('frozen',flush=True)
    tasks=[]
    for c in cost:
        for par in sorted(set(v[:4]for v in specs.values())):
            tasks.append((c,*par,None))
        tasks.extend([(c,252,21,252,5,attr[0]),(c,252,21,252,0,attr[1])])
    sets={};checks0=[];events=[];stats=[]
    with ProcessPoolExecutor(4,initializer=prepare_worker,initargs=(prepare(),))as pool:
        for j,(task,result)in enumerate(zip(tasks,pool.map(generate,tasks))):
            sets[task]=result
            print(j+1,len(tasks),flush=True)
    for c in cost:
        raw,s=assets(c);ds=s['dates']
        values={}
        with np.load(source.inp/(c+'.npz'))as z:
            assert z['dates'].tolist()==ds
            for k in controls:
                i=z['keys'].tolist().index(k)
                out={name:z[name][i]for name in z.files if name not in ['dates','keys']}
                out['crypto']=response(raw,21,252,0)[1];out['v7']=np.ones(len(ds))
                values[k]=out
        for k in allkeys+attr:
            if k in controls:
                if k==up:
                    a=allocation(c,raw,252,0);e=a['events'];obs=a['check']
                else:
                    e=[dict(cost=c,look=252,gap=0,signal=q['signal'],confirm=q['signal'],day=q['day'],step=1,goal=float(q['target']),prior=float(q['prior']),actual=float(q['actual']),moved=abs(float(q['prior'])-float(q['actual'])),turn=float(q['turn']),fee=float(q['shadow_fee']),executed=1)for q in data(source.inp,'transfers')if q['cost']==c and q['side']=='std']
                    obs=[]
            else:
                n,short,long,gap,seven=specs[k]if k in specs else (252,21,252,5 if k==attr[0]else 0,0)
                out,e,obs=sets[c,n,short,long,gap,k if k in attr else None]
                values[k]=dict(out,v7=response(raw,seven,252,1)[1]if seven else np.ones(len(ds)))
            events.extend(dict(key=k,**t)for t in e)
            checks0.extend(dict(key=k,**t)for t in obs)
            u=values[k]
            for tag,l,h in spans:
                a=[q for q in e if q['executed'] and ds[l]<=q['day']<ds[h]]
                stats.append(dict(key=k,cost=c,phase=tag,opening=u['share'][l,0],ending=u['share'][h,0],average=u['share'][l:h,0].mean(),
                    rounds=len(set(q['signal']for q in a)),steps=len(a),turn=sum(q['turn']for q in a),budget=u['crypto'][l:h].mean(),v7=u['v7'][l:h].mean(),low=sum(u['crypto'][l:h]<1.-1.e-10)))
        store(inp/(c+'.npz'),dates=ds,keys=allkeys+attr,**{n:np.stack([values[k][n]for k in allkeys+attr])for n in values[j1]})
    for name,records in [('decisions',checks0),('transfers',events),('allocation',stats)]:rowsave(inp,name+'.csv',records)
    finish(inp,dict(paths=len(values)*2,forward=0));print(verified(inp))
if __name__=='__main__':run()

