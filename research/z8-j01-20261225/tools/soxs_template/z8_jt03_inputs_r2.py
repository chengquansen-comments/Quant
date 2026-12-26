"""JT03-08. Causal pre-trade budgets; JV01 reference schedule never uses later positions."""
from .z8_jt01_scan import *
from . import z8_jt01_scan as jt
previous=inp
inp=root.with_name('z8-jt03-input-r2_20261226')
def allocate(c,raw,f,mode):
    ref=prior5.allocation(c,raw,252,0)
    if mode not in ('pause','stage','both'):return ref
    ds=raw['dates'];M=np.asarray(raw['marks'])[-len(ds):];px=M[:,:,0]
    targets=ref['target'];clk={ds.index(q['signal']):q for q in ref['events']}
    nav=[];sh=[];events=[];check=[];state=None;order=None
    units=au.x.Z1.SEED*np.array([targets[0],1.-targets[0]])/px[0]
    for i,d in enumerate(ds):
        price=px[i];v=units*price;frac=v[0]/v.sum()
        if order is not None:
            t,confirm,step,sign,goal,staged,wait,donor=order;order=None
            fill=(.25,.5,1.)[step] if staged else 1.
            ok=sign*(goal-frac)>0.
            planned=frac+fill*(goal-frac) if ok else frac
            if ok:
                a,e,fee,amount=au.engine.settle(v,[planned,1.-planned],M[i,:,1],au.x.Z1.FEES[c])
                v=np.array([a,e]);units=v/price
            else:fee=amount=0.;state=None
            events.append(dict(signal=ds[t],confirm=ds[confirm],day=d,step=step+1,goal=goal,prior=frac,actual=planned,
                turn=amount/(price@units+fee),fee=fee,executed=int(ok),wait=wait,staged=int(staged),donor=donor))
        nav.append(v.sum());sh.append(v[0]/v.sum())
        if i in clk:
            assert state is None and order is None
            sign=np.sign(targets[i]-ref['share'][i,0]);j=int(sign>0);strong=bool(f['strong'][i,j])
            state=dict(t=i,sign=sign,donor=j,staged=strong,step=0,release=None if strong and mode!='stage' else i,weak=0)
            check.append(dict(day=d,donor=j,X=f['X'][i,j],X63=f['X63'][i,j],gu=f['gu'][i,j],dx=f['dx'][i,j],strong=int(strong),actual=sh[-1],reference=ref['share'][i,0],target=targets[i]))
        if state is None:continue
        t=state['t'];sign=state['sign'];j=state['donor'];step=state['step']
        if state['release'] is None:
            if i==t:continue
            weak=not f['strong'][i,j] or (f['dx'][i,j]<=0 and f['gu'][i,j]<=0)
            state['weak']=state['weak']+1 if weak else 0
            if state['weak']<2 and i-t<5:continue
            state['release']=i
        r=state['release']
        if i!=r+5*step:continue
        goal=min(targets[t],targets[i])if sign>0 else max(targets[t],targets[i])
        if sign*(goal-sh[-1])<=0:
            events.append(dict(signal=ds[t],confirm=d,day='',step=step+1,goal=goal,prior=sh[-1],actual=sh[-1],turn=0.,fee=0.,executed=0,wait=r-t,staged=int(state['staged']),donor=j))
            state=None;continue
        order=(t,i,step,sign,goal,state['staged'],r-t,j)
        if state['staged'] and step<2:state['step']+=1
        else:state=None
    return dict(share=np.column_stack((sh,1.-np.array(sh))),nav=np.array(nav),target=targets,events=events,check=check)
def score_path(raw,mode,n,f):
    delta=prior5.response(raw,n if mode=='defense'else 21,252,0)[0]
    if mode=='pause':return delta
    desired=np.where(delta<0,.60*delta,.20*trend_score(f,mode))
    assert min(desired)>=-.6 and max(desired)<=.2+1.e-12
    return desired/.6
def build(c,raw,s,a,mode,n,f):
    z=dict(s,base=a['nav'].tolist(),shares=a['share'].tolist())
    panel=read_json(b.d.inp.PANEL)
    args,_=b.make3(c,dict(panel=z,book=raw,goals=read_json(b.g.p.INPUT/(c+'.json')),signal={}),panel)
    scores=args[0][2]
    score=score_path(raw,mode,n,f)
    scores[:,0,0]=score
    sig=read_json(b.qa.src.align.SIGNAL)[c]
    src=inspect.getsource(b.f.plan)
    line="return w,np.asarray(b['returns'])[:,1]*np.asarray(b['shares'])[:-1,1]*mult"
    assert src.count(line)==1
    ns=dict(vars(b.f));exec(src.replace(line,"factor=np.asarray(b['shares'])[:,0:1]*mult*now[:,None]*(1+tilt[:,:4])*scale[:,:4]\n    "+line+",factor,now"),ns)
    plan,semi,factor,actual=ns['plan'](args,c,sig,panel,(1,1,1,20),None)
    assert min(actual)>=.4-1.e-12 and max(actual)<=1.2+1.e-12 and np.max(abs(np.diff(actual)))<=.050000001
    return plan,semi,factor,actual
def prepare_worker(snapshot):
    boot(snapshot)
    global cache
    cache={}
def generate(task):
    c,k=task;mode,n=specs[k]
    if c not in cache:
        raw,s=assets(c)
        F,A,P,R,_=st.pct.events0.load(c)
        with np.load(source.inp/(c+'.npz'))as z:
            base={name:z[name][0]for name in ('turn','inv','votes','share')}
        cache[c]=raw,s,F,A,P,R,base
    raw,s,F,A,P,R,base=cache[c]
    f=metrics(raw,n)
    a=allocate(c,raw,f,mode)
    plan,semi,fact,series=build(c,raw,s,a,'pause'if mode=='stage'else mode,n,f)
    rem,ref=room(c,s['dates'],plan,semi)
    w=post(c,F,A,P,R,{},plan,fact,None)
    out=dict(share=a['share'],target=a['target'],semi=semi,turn=base['turn']*a['share'][:-1,1]/base['share'][:-1,1],
             inv=base['inv'],votes=base['votes'],room=rem,reference=ref,dyn25=w,crypto=series,v7=np.ones(len(s['dates'])))
    return out,a['events'],a['check']
def run():
    write_frozen(previous/'failed_run.json',dict(protocol_sha256=digest(previous/'protocol.json'),code=digest(Path(__file__).with_name('z8_jt03_inputs.py')),error="原始价格与分腿账本参数位置互换，缺 signed，输入生成阶段中止。另修复数组长度引用，无组合回测输出，信号与参数不变。"))
    inp.mkdir(exist_ok=True)
    p=read_json(scan/'protocol.json')
    p.update(strategy_id='Z8.JT03-08-inputs-r2',data_visibility=dict(failure=digest(previous/'failed_run.json'),source=verified(scan),code=digest(Path(__file__)),prior=verified(source.inp)))
    support=[]
    for c in cost:
        raw,s=assets(c)
        for n in [16,21,26]:
            f=metrics(raw,n)
            for end in [982,1187]:
                px=np.array(raw['marks'])[:,:,0];start=len(px)-len(raw['dates'])
                short=feature(px[:start+end],start,n)
                for k in ('X','strong','dx','gu','amp'):np.testing.assert_array_equal(short[k],f[k][:end])
            a=allocate(c,raw,f,'pause')
            for q in a['check']:support.append(dict(cost=c,n=n,**q))
    p['parameters']['eligible']=support
    freeze(inp,p);print('frozen',flush=True)
    tasks=list(product(cost,new));sets={};dec=[];events=[];stats=[]
    with ProcessPoolExecutor(4,initializer=prepare_worker,initargs=(prepare(),))as pool:
        for i,(job,v)in enumerate(zip(tasks,pool.map(generate,tasks))):
            sets[job]=v
            if not i%4:print(i+1,len(tasks),flush=True)
    for c in cost:
        raw,s=assets(c);ds=s['dates'];values={}
        with np.load(prior5.inp/(c+'.npz'))as z:
            assert z['dates'].tolist()==ds
            for k in controls:
                i=z['keys'].tolist().index(k)
                values[k]={name:z[name][i]for name in z.files if name not in ['dates','keys']}
        for k in allkeys:
            if k in controls:
                e=[dict(signal=q['signal'],confirm=q['confirm'],day=q['day'],step=1,goal=float(q['goal']),prior=float(q['prior']),actual=float(q['actual']),turn=float(q['turn']),fee=float(q['fee']),executed=1,wait=0,staged=0,donor=int(float(q['goal'])>float(q['prior'])))for q in data(prior5.inp,'transfers') if q['key']==k and q['cost']==c]
            else:
                values[k],e,obs=sets[c,k]
                if specs[k][0] in ('pause','stage','both'):
                    dec.extend(dict(key=k,cost=c,**t)for t in obs)
                else:
                    np.testing.assert_allclose(values[k]['share'],values[up]['share'],atol=1.e-11)
                    e=[dict(signal=q['signal'],confirm=q['confirm'],day=q['day'],step=1,goal=q['goal'],prior=q['prior'],actual=q['actual'],turn=q['turn'],fee=q['fee'],executed=1,wait=0,staged=0,donor=int(q['goal']>q['prior']))for q in e]
            events.extend(dict(key=k,cost=c,**t)for t in e)
            u=values[k]
            for tag,l,h in spans:
                a=[q for q in e if q['executed'] and ds[l]<=q['day']<ds[h]]
                v=u['crypto'][l:h]
                stats.append(dict(key=k,cost=c,phase=tag,opening=u['share'][l,0],ending=u['share'][h,0],average=u['share'][l:h,0].mean(),
                    rounds=len(set(q['signal']for q in a)),steps=len(a),turn=sum(q['turn']for q in a),budget=v.mean(),enhanced=sum(v>1.+1.e-10),low=sum(v<1.-1.e-10)))
        store(inp/(c+'.npz'),dates=ds,keys=allkeys,**{n:np.stack([values[k][n]for k in allkeys])for n in values[j1]})
    for name,records in [('decisions',dec),('transfers',events),('allocation',stats)]:rowsave(inp,name+'.csv',records)
    finish(inp,dict(paths=len(values)*2,forward=0));print(verified(inp))
if __name__=='__main__':run()
