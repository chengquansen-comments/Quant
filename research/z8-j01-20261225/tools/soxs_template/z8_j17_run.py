"""J15-J17 research only. Apply the frozen 355 reductions before reallocating the remainder."""
from .z8_jrob_run import *
from . import z8_jrob_run as baseline,z8_jrob_cap_history as prev,z8_jrob_checks as chk,z8_jrob_native as short0
root=home.with_name('z8-j15-17_20261225')
testdir=root.with_name('z8-j15-17-check_20261225')
history=root.with_name('z8-j15-17-history_20261225')
native_dir=root.with_name('z8-j15-17-native_20261225')
audit=root.with_name('z8-j15-17-audit_20261225')
splitday='2025-09-05'
settings={}
primary=[];neighbors={}
for n,title in [(15,'eth'),(16,'three'),(17,'joint')]:
    ks=[]
    for h in [25,20,30]:
        k=f'Z8.J{n}-{title}{h}@0.1.0'
        settings[k]=dict(n=n,h=h);ks.append(k)
    primary.append(ks[0]);neighbors[ks[0]]=ks[1:]
for m in ['noH','full','cash']:
    settings['Z8.J17-'+m+'@0.1.0']=dict(n=17,h=25,ablation=m)
family=list(settings)
probe=[j1,*primary]
refs=[j1]
spec={j1:parent.spec[j1],**{k:(k,15)for k in family}}
cfg={k:parent.cfg[j1] for k in spec}
def engine(*a,**kw):
    return locally(parent.engine,spec=spec,cfg=cfg,setup=locally(parent.setup,cfg=cfg))(*a,**kw)
def readw(folder,c,k):
    with np.load(folder/(c+'_targets.npz'))as f:return f['targets'][f['keys'].tolist().index(k)]
def source0(c):
    with np.load(home/f'{c}_targets.npz')as f:ds=f['dates'].tolist()
    cuts=[r['cut']for r in data(st.arc.out,c+'_frames')][:len(ds)]
    b=readw(st.pct.root,c,st.old314)
    assert ds[np.flatnonzero(b[:,3]>0)[0]]==splitday and all(t<=d for t,d in zip(cuts,ds))
    return ds,cuts,b,readw(home,c,'plain')
def signal(P,cuts,h):
    return st.logic.build(P,cuts,st.diagnostic.syms,dict(st.params[style],center=h))[0]
def support():
    ds,cuts,b,_=source0('main');p=st.diagnostic.load()
    out=[]
    for h in (20,25,30):
        s=signal(p,cuts,h);cash=st.alloc.generate(b,s,'cash',.35)
        for j in [1,2,3]:
            available=(b[:,j]>0)&((b-cash).sum(1)>1.e-10)
            for tag,mask in [('own',s[:,j,0]>0),('relative',s[:,j,1]>0),('both',s[:,j].min(1)>0)]:
                for val in [True,False]:
                    for a,l,r in [('pre',0,ds.index(splitday)),('post',ds.index(splitday),len(ds)-1)]:
                        ids=np.flatnonzero((available&(mask==val))[l:r])+l
                        out.append(dict(h=h,asset='ESH'[j-1],tag=tag,side=val,epoch=a,days=len(ids),runs=int(sum(np.diff(np.r_[-5,ids])>1)),years=dict(Counter(ds[i][:4]for i in ids))))
    return out
def generate(b,S,plain,par):
    n=par['n'];alt=par.get('ablation','')
    cash=st.alloc.generate(b,S,'cash',.35)
    if alt=='cash':return cash
    w=cash.copy()
    prevH=0.;streak=0
    for i in range(len(b)):
        orig=b[i,1:4];z=cash[i,1:4].copy()
        amount=max(0.,sum(orig)-sum(z))
        own,rel=S[i,1:].T
        scores=np.maximum(0.,[rel[0],own[1],min(own[2],rel[2])])
        if n==15:
            scores[2]=0.
            if own[0]<=0:scores[0]=0.
        if n==17:
            scores=np.minimum(own,rel).clip(0)
            if alt=='noH':scores[2]=0.
        room=(orig*1.35-z).clip(0)
        # No HYPE top-up through a prior reversal restriction, or on a zero weight.
        if b[i,3]>plain[i,3]+1.e-12 or b[i,3]<plain[i,3]-1.e-12:scores[2]=0.
        scores[orig<=1.e-10]=0.
        if n==17 and alt!='full':amount*=max(scores)
        lead=scores*orig
        streak=streak+1 if amount>0 and lead[2]>0 else 0
        room[2]=min(room[2],orig[2]*(prevH+(.10 if streak>=2 else .05)))
        for _ in range(3):
            if sum(lead)<=1.e-12 or amount<=1.e-12:break
            inc=np.minimum(amount*lead/sum(lead),room)
            z+=inc;room-=inc;amount-=sum(inc);lead[room<=1.e-12]=0.
        prevH=(z[2]-cash[i,3])/orig[2] if orig[2]>1.e-10 else 0.
        w[i,1:4]=z
    assert (w>=cash-1.e-12).all() and (w[:,1:4]<=1.35*b[:,1:4]+1.e-12).all()
    assert (w[:,1:4].sum(1)<=b[:,1:4].sum(1)+1.e-10).all() and np.all(w[b==0]==0)
    return w
def control(c):
    ds,cuts,b,plain=source0(c);assert ds==du.dates
    P=st.diagnostic.load()
    s={n:signal(P,cuts,n)for n in [20,25,30]}
    out={'dyn25':readw(home,c,'dyn25')}
    np.testing.assert_array_equal(out['dyn25'],st.alloc.generate(b,s[25],'redirect',.35))
    stop=ds.index(splitday)+74
    z={k:{t:v for t,v in m.items()if t<=cuts[stop-1]}for k,m in P.items()}
    for h in s:np.testing.assert_allclose(s[h][:stop],signal(z,cuts[:stop],h),rtol=0,atol=1.e-11)
    for k,p in settings.items():
        x=s[p['h']]
        out[k]=generate(b,x,plain,p)
        np.testing.assert_array_equal(out[k][:stop],generate(b[:stop],x[:stop],plain[:stop],p))
    np.testing.assert_allclose(out[primary[1]][:ds.index(splitday)],out['dyn25'][:ds.index(splitday)],atol=1.e-12)
    return out
def prepare():
    state=baseline.prepare()
    for c in cost:du.control[c]=control(c)
    state['control']=du.control
    return state
def protocol():
    p=read_json(home/'protocol.json')
    for n,h in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(n))==h
    for n,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/n)==h
    p.update(strategy_id='Z8.J15-J17',baseline=j1,controls=refs,variants=settings,
      data_visibility=dict(code={**p['data_visibility']['code'],Path(__file__).name:digest(Path(__file__)),Path(gate.__file__).name:digest(Path(gate.__file__))},parent={q.name:verified(q)for q in (home,baseline.root,prev.out,st.pct.root,st.out,st.arc.out,original_audit.testdir)}),
      scoring='以J01为唯一替代门槛。双成本各段年化不降、自然日最大回撤下降、实际最大单币占加密比例与占账户比例均下降作为目标；两档共同收盘Calmar严格提高。沿用原大增量门槛，年化增20点且日历回撤不增或年化不降且日历回撤下降5点。按双成本较低Calmar选择。沿用z2-robustness@1.0.0全部门槛，无保险例外。独立前瞻0，不调参。')
    p['parameters']=dict(support=support(),primary=primary,neighbors=neighbors,conditions=conditions,events=groups(),limits=gate.LIMITS,
      hypothesis='仅相对抗跌会导致弱市集中，承接资格对称和留现或能缓和尾部。若收益和匹配敞口后表现落后，或现金导致加密内部更集中，否决。只改变转配。沿用314-252、355动态周期及原减仓、195与351投票15、345成交。正向分数乘314目标分配，最多1.35倍该腿。J15原规则但ETH自身不正不能接；J16新增HYPE按自身与相对较小分数；J17三者取两者正值中较小者，释放额乘最强合格分数，按分数×本金目标分配，余量留现。HYPE受反转改动时禁接，增量首轮至多原腿5点连续确认10点，资格消失即撤增量。邻域为中心20/30。J17-noH禁H承接，full取消部分留现，cash全留现。',
      evaluation='主样本1300期，以2025-09-05收盘初次入篮切982及318个收益，跨界不重开，分段重置高水位。浓度按各期末模拟成交存量计，含BTC，非空期平均最大份额、HHI和账户最大币种敞口、尾分位，额外剔除单币期。13段撤销每一段和跨成本前三重跑，逐年撤销，原生94期四本金、5组替换、同预留现金、延迟一日、减半流动性、穿透5bp、减半成交与换仓积压、等平均总敞口缩放加再平衡费。扩展及滚动504训练，126期预热后自631起每126期留一日隔离选主规格及J01。累计历史族及新增12项八块六块PBO、DSR，正倒排分段和全窗。')
    return p
def job(t):
    c,k,scenario=t
    y=engine(*t)
    row,paths,tr=locally(original_run.worker,engine=lambda *a:y,controls=[],probe=probe)(t)
    if k==j1:
        nav,cal=baseline.reference(k,c,scenario)
        np.testing.assert_array_equal(y.nav,nav)
        np.testing.assert_array_equal(y.calendar,cal)
    if k==primary[1] and scenario=='normal':
        nav=baseline.reference(j1,c)[0]
        np.testing.assert_allclose(nav[:983],y.nav[:983],rtol=1.e-10)
    # Calendar ledger rows after the first close. Only actual fills count.
    ledger=y.source['ledger']
    held=np.array([np.asarray(v[5][:4])*v[6][:4]/v[4]for v in ledger])
    ix=du.ctx[c,'funded'].ix[1:]-1
    assert [ledger[i][0]for i in ix]==du.dates[1:]
    intent=np.array([(1-q['reserve'])*q['cratio']*w[:4] for w,q in zip(y.intent,y.trace)])
    assert np.all(abs(held[ix]).sum(1)<=y.gross[1:]+1.e-9)
    return row,paths+(held[ix],intent,y.crypto_turn),tr
def run():
    root.mkdir(exist_ok=True)
    with du.u.r.catalog_lock(root):
        freeze(root,protocol());print('frozen',digest(root/'protocol.json'),flush=True)
        state=prepare()
        for c in cost:store(root/(c+'_targets.npz'),keys=list(du.control[c]),targets=np.stack(list(du.control[c].values())),dates=du.dates)
        tasks=[(c,k,s)for s in conditions for k in (spec if s=='normal' else probe) for c in cost]
        res=[]
        with ProcessPoolExecutor(5,initializer=boot,initargs=(state,))as pool:
            for i,v in enumerate(pool.map(job,tasks)):
                res.append(v)
                if i%8==0:print(i+1,len(tasks),flush=True)
        rowsave(root,'metrics.csv',[r[0]for r in res])
        rowsave(root,'ledger.csv',[q for r in res for q in r[2]])
        store(root/'paths.npz',dates=du.dates,**{n:np.stack([q[1][i]for q in res])for i,n in enumerate(['nav','cal','gross','legs','reserve','exp','turn','held','intent','coin_turn'])})
        finish(root,dict(paths=len(res),forward=0));print(verified(root))
if __name__=='__main__':run()
