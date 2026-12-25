"""Rebuild the continuous BTC rotation plus two-alt basket without HYPE migration."""
from .z8_j27_withdrawals import *
from . import z3_budget79 as b,z8_confirm_bridge as br,z8_j27_withdrawals as withdrawal
from tools.market import jm8_v11 as jm
basket=root.with_name('z8-j26-baskets_20261225')
j27=root.with_name('z8-j27-episodes_20261225')
split=982
def protocol():
    p=read_json(root/'protocol.json');b.verify()
    q=read_json(b.OUT/'protocol.json')
    for c,h in q['data_visibility']['inputs3'].items():assert digest(b.RUN/(c+'.json'))==h
    for f,h in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==h
    for n,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/n)==h
    p.update(strategy_id='Z8.J26-baskets',baseline=j1,controls=[j1,j25],variants={k:'Z8.J26-two-'+k[3:6]+'@0.1.0'for k in [j1,j25]},
      parameters=dict(split=split,events=groups(),conditions=['normal','delay','half','stuck'],source=b.idof(False,20),look=63),
      execution=p['execution']+' 虚拟双币沿用Z3.79的独立三腿续跑，BTC轮换、ETH和SOL，重算风险与351、314、355、345、195、第三仓可用空间和实际库存。V7日净损益代理，日级决策，分钟仅判成交。全窗连续复利，入篮分段不重开。未改正式策略。',
      scoring='检验J25增量是否由HYPE迁移产生。按各自同篮子J01计算J25的相对终值，再作比值差与对数差。双币同窗也改善则不能将反转归功于HYPE。基于2025-09-05时点核对库存净值连续，历史反事实，非独立前瞻。',
      data_visibility=dict(parent={d.name:verify(d)for d in [root,b.OUT,home,st.arc.out,du.inputs.out,du.panel.out]},inputs=q['data_visibility']['inputs3'],
        files={Path(n).name:digest(Path(n))for n in [__file__,b.__file__,b.f.__file__,st.pct.calc.__file__,st.pct.rule.__file__,br.__file__,guard24.__file__,b.d.inp.PANEL]}))
    return p
def no_hype(c,ds):
    # Regenerate unrounded decomposition, validate against sealed positions and documented clock.
    o=read_json(b.RUN/(c+'.json'));book=o['panel'];raw=o['book']
    assert ds==book['dates']==raw['dates']and ds[split]==b.HYPE
    panel0=read_json(b.d.inp.PANEL)
    args,sig=b.make3(c,o,panel0)
    src=inspect.getsource(b.f.plan)
    line="return w,np.asarray(b['returns'])[:,1]*np.asarray(b['shares'])[:-1,1]*mult"
    assert src.count(line)==1
    src=src.replace(line,"factor=np.asarray(b['shares'])[:,0:1]*mult*now[:,None]*(1+tilt[:,:4])*scale[:,:4]\n    "+line+",factor")
    ns=dict(vars(b.f));exec(src,ns)
    w,y,factor=ns['plan'](args,c,sig,panel0,(1,1,1,20),None)
    rec=read_json(b.OUT/'plans.json');assert rec['dates']==ds
    plan,semi=map(np.array,rec['plans'][c][b.idof(False,20)])
    np.testing.assert_allclose(w,plan,rtol=0,atol=1.e-10)
    np.testing.assert_allclose(y,semi,rtol=0,atol=1.e-10)
    F,A,P,R,_=st.pct.events0.load(c)
    F=[dict(t)for t in F[:len(ds)]]
    for i,u in enumerate(F):
        t=u['cut'];v=sig[t]['signal']
        np.testing.assert_allclose(np.array(v)*factor[i],plan[i,:4],atol=1.e-10)
        for a,values in [('base',v),('scale',factor[i]),('final',plan[i,:4])]:
            for name,val in zip('BESH',values):u[a+name]=val
    # Use original pre-migration profiles for the donor prior to the reversal cap.
    from tools.market import jm5_merge_three as three
    pr=jm.verify_selection()['parameters']
    zs=three.jm5.jm4.zscore
    syms=st.pct.events0.syms
    A={(d,s):dict(v)for (d,s),v in A.items()if s!=syms[2]}
    for s in syms[:2]:
        rel={d:P[s][d][0]/P['BTCUSDT'][d][0] for d in sorted(P[s])if d in P['BTCUSDT']}
        vals={n:zs.zscores(rel,n)for n in {t[s]['days']for t in pr.values()}}
        for (d,s0),v in A.items():
            if s0!=s or d<b.HYPE or not int(v['flag']):continue
            par=pr[v['regime']][s];n=par['days']
            v['before']=three.prior.WEIGHT*min(par['maximum'],zs.gear(vals[n].get(d,0.),None,zs.Rule('relative',n,1,par['slope'],False)))
    spec0=st.pct.cfg[st.old314]
    features=st.pct.rule.panel(A,P,syms,spec0['n'])
    fn=inspect.getsource(st.pct.calc.targets)
    assert fn.count("has=t>'2025-09-04'")==1
    ns=dict(vars(st.pct.calc));exec(fn.replace("has=t>'2025-09-04'","has=False"),ns)
    pv=st.pct.priorV
    donor={k:ns['targets'](F,A,R,P,pv.cfg[v])for k,v in [('step',pv.stage),('hold',pv.hold)]}
    w0=st.pct.rule.make(F,A,syms,features,donor,plan[:,:4],spec0)[0]
    assert np.all(w0[:,3]==0)
    P0=st.diagnostic.load();P0['HYPEUSDT']={}
    score=prior17.signal(P0,[u['cut']for u in F],25)
    base=st.alloc.generate(np.column_stack([w0,plan[:,4:]]),score,'redirect',.35)
    ref=readw(home,c,'dyn25')
    np.testing.assert_allclose(base[:split],ref[:split],atol=1.e-10,rtol=0)
    base[:split]=ref[:split]
    px=np.asarray(raw['marks'])[:,:,0];start=raw['sessions'].index(ds[0])
    vol=np.stack([du.signal.vol(n,px,start)for n in [63,126,252]],axis=1)
    voters=vol[:,:,1]/vol.sum(2)
    shares=np.asarray(book['shares'])
    def shadow(*a):return 0.,0.,0.
    shadow.last=dict(eligible=0.)
    ref0=br.x.engine.replay(du.market,ds,plan,semi,du.u.COST[c],du.core,allocation=shadow,full=True)
    room=br.budget(ds,(plan,semi),ref0)
    orig=read_json(du.signal.sleeves/'ledger.json')[c]
    def exposure(x):
        return np.abs(np.array(x['signed'])[:-1,4:,4:].sum(1)).sum(1)*np.asarray(x['shares'])[:-1,1]
    turn=du.turn7[c]*exposure(book)/exposure(orig)
    assert np.isfinite(turn).all() and min(turn)>=-1.e-10
    return dict(dates=ds,dyn25=base,plain=plan,semi=semi,share=shares,inv=vol[:,2],votes=voters,room=room,turn=turn,reference=ref0['nav'])
def set_two(c,src):
    w=src['dyn25'];du.control[c]={'dyn25':w}
    du.clock[c]=(src['plain'],src['semi']);du.turn7[c]=src['turn']
    d=du.ctx[c,'funded'];d.room=src['room'];d.nav=src['reference']
    for q in du.riskbook[c].values():q.update(inv=src['inv'],votes=src['votes'],shares=src['share'])
def plan25(c):
    w=du.control[c]['dyn25'];p=old24.settings[j25]
    x=old24.panel()[:,:3];d=np.zeros(len(w));P=old24.feeds()[1]
    ratio=guard24.factors(w,P,d,d>0,x,p);v=w.copy();v[:,2]*=ratio
    return v
def run():
    basket.mkdir(exist_ok=True)
    freeze(basket,protocol())
    state=checks24.cached();boot(state)
    z=dict(np.load(root/'paths.npz'));ds=z['dates'].tolist()
    idx={(q['cost'],q['key'],q['scenario']):i for i,q in enumerate(data(root,'metrics'))}
    for c in cost:
        obj=no_hype(c,ds)
        for key,x in [('room',du.ctx[c,'funded'].room),('votes',du.riskbook[c][vote]['votes']),('share',du.riskbook[c][vote]['shares']),('semi',du.clock[c][1])]:
            np.testing.assert_allclose(obj[key][:split],x[:split],atol=1.e-9,rtol=1.e-10)
            obj[key][:split]=x[:split]
        set_two(c,obj);du.control[c][j25]=plan25(c)
        store(basket/(c+'_two.npz'),**obj,cut=du.control[c][j25])
        print('verified inputs',c,flush=True)
    tasks=[(c,k,t)for t in ['normal','delay','half','stuck']for k in (j1,j25)for c in cost]
    res=[]
    with ProcessPoolExecutor(4,initializer=boot,initargs=(state,))as pool:
        for (c,k,t),u in zip(tasks,pool.map(twojob,tasks)):
            i=idx[c,k,t]
            np.testing.assert_allclose(u[1][0][:split+1],z['nav'][i,:split+1],rtol=1.e-11)
            np.testing.assert_allclose(u[1][7][:split],z['held'][i,:split],atol=1.e-11)
            assert np.max(abs(u[1][7][:,3]))==0 and np.max(abs(u[1][10][:,3]))==0
            res.append(u)
    rowsave(basket,'metrics.csv',[u[0]for u in res])
    store(basket/'paths.npz',dates=ds,**{n:np.stack([q[1][i]for q in res])for i,n in enumerate(['nav','cal','gross','legs','reserve','exp','turn','held','intent','coin_turn','coinp'])})
    finish(basket,dict(paths=len(res),forward=0,periods=318));print(verified(basket))
def twojob(t):
    y=engine(*t)
    row,paths,tr=locally(prior17.job,engine=lambda *a:y,primary=[None,None],probe=[],j1='ignore')(t)
    return row,paths+(y.source['coinp'],)
if __name__=='__main__':run()
