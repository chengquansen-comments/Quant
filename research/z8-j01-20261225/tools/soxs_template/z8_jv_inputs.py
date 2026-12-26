"""JV01–04. Pre-trade targets from frozen J01 input streams. No orders."""
from .z8_j54_run import *
from . import z8_j26_baskets as bt, z2_baseline_transfer_audit as au, z8_j54_run as prev54
b=bt.b
inp=root.with_name('z8-jv-signals_20261226')
runpath=root.with_name('z8-jv01-04_20261226')
checks=root.with_name('z8-jv-audit_20261226')
nativepath=root.with_name('z8-jv-native_20261226')
assessment=root.with_name('z8-jv-summary_20261226')
specs={};neighbors={};primary=[]
for j,layer in enumerate(['capital','coins','votes','joint'],1):
    for side in ['down','up']:
        keys=[]
        for mix in [100,90,75]:
            k=f'Z8.JV{j:02d}-{side}{mix}@0.1.0'
            specs[k]=dict(layer=layer,side=side,mix=mix)
            keys.append(k)
        primary.append(keys[0]);neighbors[keys[0]]=keys[1:]
new=list(specs);allkeys=[j1,*new];probe=[j1,*primary];focus=primary[0]
def risk(r,side,mix):
    full=r.std(axis=-1,ddof=1)
    part=np.minimum(r if side=='down'else -r,0.)
    half=np.mean(part**2,axis=-1)
    # sqrt(2) cancels after normalization for pure semi-deviation. Use it only in perturbations.
    a=mix/100.
    v=np.sqrt(half) if mix==100 else np.sqrt((1-a)*full**2+2*a*half)
    return np.maximum(v,1.e-6)
def assets(c):
    return read_json(du.signal.raw/'ledger.json')[c],read_json(du.signal.sleeves/'ledger.json')[c]
def capital(c,raw,book,side,mix):
    marks=np.asarray(raw['marks']);px=marks[:,:,0];ds=book['dates'];sessions=raw['sessions']
    start=sessions.index(ds[0]);assert start>=253 and sessions[start:]==ds
    r=px[1:]/px[:-1]-1
    rows=np.arange(start,len(px));rows[0]-=1
    vals=[]
    for n in [63,126,252]:
        v=risk(np.lib.stride_tricks.sliding_window_view(r,n,axis=0),side,mix)
        vals.append(v[rows-n])
        for j in (0,1,981,982,1300):
            np.testing.assert_allclose(vals[-1][j],risk(r[rows[j]-n:rows[j]].T,side,mix),rtol=1.e-12)
    a=np.stack(vals,axis=1);voters=a[:,:,1]/a.sum(2)
    vol=np.full(len(px),np.nan);vol[252:]=np.clip(v[:,1]/v.sum(1),.35,.65)
    sim=au.engine.outer(sessions,px,marks[:,:,1],au.x.Z1.RULE,start=start,vol=vol,fee_rate=au.x.Z1.FEES[c],seed=au.x.Z1.SEED,detail=True)
    share=sim['leg']/sim['nav'][:,None]
    if not mix:
        np.testing.assert_allclose(share,book['shares'],atol=1.e-11)
        np.testing.assert_allclose(sim['nav'],book['base'],rtol=1.e-11)
        v0,v1,v2=du.signals(c)
        np.testing.assert_allclose(v1,voters,atol=1.e-11)
        share=v2
    return dict(share=share,nav=sim['nav'],votes=voters,inv=a[:,2],target=vol[rows],trades=sim['trades'])
def coeff(A,P,side,mix):
    syms=st.pct.events0.syms
    source=bt.jm.source_tool()
    dates=sorted(d for d,s in A if s==syms[2] and d>=b.HYPE and d<='2026-12-10')
    lo,hi=map(lambda v:dict.fromkeys(syms,v),[.25,.38])
    u={};seen={}
    for d in dates:
        month=d[:7]+'-01'
        if month not in seen:
            days=[str(date.fromisoformat(month)-timedelta(days=n))for n in range(60,-1,-1)]
            px=np.array([[P[s][a][0]for a in days]for s in syms])
            x=1/risk(np.log(px[:,1:]/px[:,:-1]),side,mix)
            seen[month]=source.bounds.bounded(dict(zip(syms,x/x.sum())),lo,hi)
        q=seen[month]
        if not mix:np.testing.assert_allclose([float(A[d,s]['coef'])for s in syms],list(q[s]for s in syms),atol=1.e-9,rtol=0,err_msg=d)
        for s in syms:u[d,s]=q[s]
    return u
def post(c,F0,A0,P,R,co,plan,factor,baseplan):
    F=[q.copy()for q in F0[:len(plan)]];syms=st.pct.events0.syms
    A={k:dict(v,coef=co.get(k,v['coef'])) for k,v in A0.items()}
    w=plan.copy()
    marks=b.x.pressure.probe.peak.study.readings({s:{d:x[0]for d,x in P[s].items()}for s in syms})[15,False]
    sig=read_json(b.qa.src.align.SIGNAL)[c]
    for i,q in enumerate(F):
        t=q['cut'];x=np.array([float(q['base'+s])for s in 'BESH'])
        if t>=b.HYPE and x[1:].sum()>1.e-10:
            def calc(src):
                scores=np.array([float(src[t,s]['signal'])*float(src[t,s]['coef']) for s in syms])
                hype=min(1/3,scores[2]/scores.sum())
                ratio=np.r_[scores[:2]*(1-hype)/scores[:2].sum(),hype]
                gross=(float(R[t]['ETH'])+float(R[t]['SOL']))*sig[t]['mult']
                ans=b.x.pressure.probe.peak.study.assign(dict(zip(syms,ratio*gross)),dict(zip(syms,x[1:] if sum(x[1:])<gross-1.e-12 else ratio*gross)),marks,t,1.)
                return np.array(list(ans.values()))
            np.testing.assert_allclose(calc(A0),x[1:],atol=1.e-9,rtol=0,err_msg=t)
            x[1:]=calc(A)
        w[i,:4]=x*factor[i]
        for name,values in [('base',x),('scale',factor[i]),('final',w[i,:4])]:
            for s,v in zip('BESH',values):q[name+s]=v
    params=st.pct.cfg[st.old314];pv=st.pct.priorV
    feat=st.pct.rule.panel(A,P,syms,params['n'])
    donors={k:st.pct.calc.targets(F,A,R,P,pv.cfg[v])for k,v in [('step',pv.stage),('hold',pv.hold)]}
    alt=st.pct.rule.make(F,A,syms,feat,donors,w[:,:4],params)[0]
    score=bt.prior17.signal(st.diagnostic.load(),[u['cut'] for u in F],25)
    return st.alloc.generate(np.column_stack([alt,w[:,4:]]),score,'redirect',.35)

def coreplan(c,book,raw,a):
    z=dict(book,base=a['nav'].tolist(),shares=a['share'].tolist())
    args,_=b.make3(c,dict(panel=z,book=raw,goals=read_json(b.g.p.INPUT/(c+'.json')),signal={}),read_json(b.d.inp.PANEL))
    sig=read_json(b.qa.src.align.SIGNAL)[c]
    src=inspect.getsource(b.f.plan)
    line="return w,np.asarray(b['returns'])[:,1]*np.asarray(b['shares'])[:-1,1]*mult"
    assert src.count(line)==1
    ns=dict(vars(b.f));exec(src.replace(line,"factor=np.asarray(b['shares'])[:,0:1]*mult*now[:,None]*(1+tilt[:,:4])*scale[:,:4]\n    "+line+",factor"),ns)
    return ns['plan'](args,c,sig,read_json(b.d.inp.PANEL),(1,1,1,20),None)
def room(c,ds,plan,semi):
    def shadow(*a):return 0.,0.,0.
    shadow.last=dict(eligible=0.)
    ref0=bt.br.x.engine.replay(du.market,ds,plan,semi,du.u.COST[c],du.core,allocation=shadow,full=True)
    return bt.br.budget(ds,(plan,semi),ref0),ref0['nav']
def baseline(c,deep=False):
    raw,s=assets(c);ds=s['dates'];a=capital(c,raw,s,'down',0)
    F,A,P,R,_=st.pct.events0.load(c);co=coeff(A,P,'down',0)
    w=readw(home,c,'dyn25')
    factor=np.array([[float(q['scale'+x])for x in 'BESH'] for q in F[:len(w)]])
    plan,semi,v=coreplan(c,s,raw,a)
    for name,g,h in [('plan',plan,du.clock[c][0]),('semi',semi,du.clock[c][1]),('scale',v,factor),('targets',post(c,F,A,P,R,co,plan,v,None),w)]:
        print(c,name,np.max(abs(g-h)),flush=True)
        np.testing.assert_allclose(g,h,atol=1.e-9,rtol=0)
    if deep:
        rem,ref=room(c,ds,plan,semi)
        print('room',max(abs(rem-du.ctx[c,'funded'].room)),flush=True)
        np.testing.assert_allclose(rem,du.ctx[c,'funded'].room,atol=1.e-9,rtol=0)
    return raw,s,a,F,A,P,R,factor

def protocol():
    p=read_json(prev54.runpath/'protocol.json')
    assert registration.configuration()['strategy']==j1
    for f,h in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==h
    for f,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/f)==h
    ev=st.pct.events0
    assert digest(ev.d/'prices.json')==read_json(ev.source.out/'protocol.json')['data_visibility']['files']['prices.json']
    sources={q.name:verified(q)for q in [prev54.runpath,prev54.checks,root,home]}
    sources.update({q.name:verify(q)for q in [ev.source.out,du.signal.raw,du.signal.sleeves]})
    support=[]
    for c in cost:
        raw,s=assets(c)
        for side,r in [('std',0),*product(['down','up'],[100,90,75])]:
            a=capital(c,raw,s,side,r)
            for ph,l,h in spans:
                ix=a['votes'][l:h]>.5
                support.append(dict(cost=c,side=side,mix=r,phase=ph,crypto=ix.sum(0).tolist(),v7=(~ix).sum(0).tolist(),changes=(ix[1:]!=ix[:-1]).sum(0).tolist(),transfers=[v[1]for v in a['trades']if s['dates'][l]<=v[1]<s['dates'][h]]))
    p.update(strategy_id='Z8.JV01-04-inputs',baseline=j1,controls=[j1],variants=specs,capital=size,
      parameters=dict(primary=primary,neighbors=neighbors,support=support,events=groups(),conditions=cases34,limits=gate.LIMITS,
        family=79,trial_sensitivity=2680,split=982,clock='J01冻结历史共同收盘。加密日线UTC20，月首按完整日线更新，提前收盘不读未完成日线。纽约共同日净值双侧预热252个简单收益，首个点使用前一收盘；每奇数月首个共同收盘偏差严格大于25点才锁定，下一共同收盘调整，目标35%至65%。',
        measure='原样本标准差。负半波动为全窗内负收益平方和除总期数再开根，正半同理，非该侧记0，下限1e-6。邻域保留10%或25%标准方差，单边二阶矩乘二归一。三币60日对数收益按原月钟，系数25%至38%，HYPE初分上限三分之一。351按63/126/252低波投票。无新阈值。'),
      execution='JV01仅本金，JV02仅三币，JV03仅351，JV04三者同向联合。锁定原子策略收益信号与风险预授权，按新份额重建目标、V7净损益、预留与351，三币按原始篮子总量与15日优先减仓重建314和355。月度系数不反向改写本金层预热序列。7.5万固定规模库存连续，主压单边10/30基点，分钟只判成交，10万复利和94期原生另报。无委托。',
      scoring='检验下行能否减少损失且保留上涨，或上行能否抑制追涨。若主要来自改变单次调拨时点、等敞口反转、错失反弹或期段不稳则否决。双成本较低共同Calmar，年化增20点且回撤不增或回撤减5点且年化不降。全部z2-robustness@1.0.0，邻档90/75，首尾126/252，13个时间块逐段和前三、年度、5种第三仓替换、504滚动与扩展、延迟及成交冲击、等平均敞口。6/8块PBO与DSR。时序切换在事先并行可见的各自目标间切换，成交库存连续。独立前瞻0，调拨稀疏不用于择时调参。',
      data_visibility=dict(sources=sources,code={Path(q.__file__).name:digest(Path(q.__file__))for q in [au,au.engine,bt,b,b.f,st.pct.rule,st.pct.calc,bt.br,b.x.pressure.probe.peak.study,du]},script=digest(Path(__file__)),signal=digest(b.qa.src.align.SIGNAL),panel=digest(b.d.inp.PANEL)))
    return p
def run():
    inp.mkdir(exist_ok=True)
    freeze(inp,protocol());print('frozen',flush=True)
    boot(prepare());ds=du.dates;events=[];months=[];annual=[]
    for c in cost:
        raw,s,a,F,A,P,R,factor=baseline(c,True)
        origin=dict(share=a['share'],votes=a['votes'],inv=a['inv'],target=a['target'],dyn25=readw(home,c,'dyn25'),
            semi=du.clock[c][1],turn=du.turn7[c],room=du.ctx[c,'funded'].room,reference=du.ctx[c,'funded'].nav)
        values={j1:origin}
        for side,mix in [('std',0),*product(['down','up'],[100,90,75])]:
            v=capital(c,raw,s,side,mix)
            co=coeff(A,P,side,mix)
            for d,t in co:
                if t=='ETHUSDT'and (d==b.HYPE or d.endswith('-01')):
                    months.append(dict(cost=c,side=side,mix=mix,day=d,**{j:co[d,j]for j in st.pct.events0.syms}))
            for ph,l,h in spans:
                annual.append(dict(cost=c,side=side,mix=mix,phase=ph,opening=v['share'][l,0],ending=v['share'][h,0],average=v['share'][l:h,0].mean(),mean_target=v['target'][l:h].mean(),votes=(v['votes'][l:h]>.5).mean()))
            for d,t,amount,fee in v['trades']:
                i=ds.index(d);events.append(dict(cost=c,side=side,mix=mix,signal=t,day=d,prior=v['share'][i-1,0],target=v['target'][i-1],actual=v['share'][i,0],turn=amount,shadow_fee=fee))
            if not mix:continue
            plan,semi,fact=coreplan(c,s,raw,v)
            rem,ref=room(c,ds,plan,semi)
            newcap=dict(share=v['share'],target=v['target'],semi=semi,room=rem,reference=ref,turn=origin['turn']*v['share'][:-1,1]/a['share'][:-1,1])
            for k,q in specs.items():
                if (q['side'],q['mix'])!=(side,mix):continue
                key=q['layer'];r=dict(origin)
                if key in ('capital','joint'):r.update(newcap)
                if key in ('votes','joint'):r.update(inv=v['inv'],votes=v['votes'])
                if key!='votes':
                    w,y=(plan,fact)if key!='coins'else(du.clock[c][0],factor)
                    r['dyn25']=post(c,F,A,P,R,co if key!='capital'else {},w,y,None)
                    if key=='coins':
                        np.testing.assert_allclose(r['dyn25'][:982],origin['dyn25'][:982],atol=1.e-10)
                        r['dyn25'][:982]=origin['dyn25'][:982]
                values[k]=r
            print(c,side,mix,flush=True)
        store(inp/(c+'.npz'),dates=ds,keys=allkeys,**{n:np.stack([values[k][n]for k in allkeys])for n in origin})
    for fn,rows in [('transfers',events),('monthly',months),('allocation',annual)]:rowsave(inp,fn+'.csv',rows)
    finish(inp,dict(configs=len(allkeys),forward=0));print(verified(inp))
if __name__=='__main__':run()
