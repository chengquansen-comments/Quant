"""Frozen trial engine. Pure PnL observer on the original J01 settlement code."""
from .z8_j20_inputs import *
from . import z8_j20_inputs as inp
@lru_cache(None)
def observed():
    src=inspect.getsource(du.settled.replay)
    for old,new in [('contributions=[]','coinp=[];contributions=[]'),('legs.append(part)','coinp.append(pieces[:4].copy());legs.append(part)'),('return dict(legs=', 'return dict(coinp=np.array(coinp),legs=')]:
        assert src.count(old)==1
        src=src.replace(old,new)
    env=dict(vars(du.settled));exec(compile(src,'<J20 PnL observer>','exec'),env)
    mod=SimpleNamespace(**(vars(du)|dict(settled=SimpleNamespace(replay=env['replay']))))
    return locally(parent.engine,du=mod,spec=spec,cfg=cfg,setup=locally(parent.setup,cfg=cfg))
def engine(*args,**kw):return observed()(*args,**kw)
def protocol():
    p=read_json(prior17.root/'protocol.json')
    for f,h in p['data_visibility']['code'].items():assert digest(Path(__file__).with_name(f))==h,f
    for n,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/n)==h
    p.update(strategy_id='Z8.J18-J20',baseline=j1,controls=controls20,variants=settings,
        data_visibility=dict(parent={q.name:verified(q)for q in [home,prior17.root,prior17.history,prior17.audit,st.pct.root,st.out,du.panel.out]},code={**p['data_visibility']['code'],**{Path(f).name:digest(Path(f))for f in [__file__,math20.__file__,inp.__file__]}}),
        scoring='原J01强基线，另列J17与355减仓后释放额全留现。主验J20。双成本各段年化不降、自然日回撤下降、实际币种对下行偏差的最大正贡献占比下降且绝对最大正贡献不升，要求全期共同收盘Calmar提高。大增量门槛沿用年化增20点且回撤不升或回撤减5点且年化不降。按双成本较低共同Calmar排名。z2-robustness@1.0.0全部门槛，不豁免。前瞻0。')
    p['parameters']=dict(primary=primary,neighbors=neighbors,events=groups(),conditions=conditions,support=support20(),limits=gate.LIMITS,
      hypothesis='J18避免弱市继续加码，J19把奖励限制在近期净期望为正的资产，J20限制对组合下跌共振最大的腿。反例是参与反弹不足、风险估计漂移、低风险币挤占收益或改善只靠现金。只转配355释放的额度，原始许可、总额、195、351、345不变。不借新杠杆。',
      risk='以当期减仓后的币种名义w及最近已知J01核心缩放系数，在过去63个完整共同收盘的每单位合约净收益X（价格与资金费）上重估，叠加同日J01的V7与第三仓净损益率。背景来自冻结基线，不使用候选未来持仓。D为组合收益负部平方均值的平方根，边际为E[min(R,0)X]/D。把314减仓前山寨币正边际×权重之和按有仓腿均分，减去各腿减仓后已用额度，再除以正边际得到新增名义上限。非正边际只受名义约束。按剩余可接额度分配，余量留现。另测只算加密、单位边际相同、用尽可接额度、相同转配总量按原强度分配。成交后的验证独立使用各候选实际逐腿净损益，重新分解总组合下行半偏差。报告最大币正贡献占四币正贡献、占全部正贡献、各币带符号贡献、HHI、绝对风险及亏损日指标。',
      rules='同J16接收许可，ETH相对BTC、SOL自身、HYPE二者较弱分数须正。HYPE反转目标变化时禁接。J18对同步合约等权收益复利为正才允许按信号×314目标转配。J19按胜率×平均盈利减(1-胜率)×平均亏损，再除以下行半偏差，正值乘原额度。每腿最高1.35倍314目标，新增首步ETH/SOL为原腿10%、HYPE为5%，连续可接时倍增，失去资格撤增量。邻档42/84。窗口未满含HYPE上市预热时沿用J01。无HYPE不以占位价算收益。same为等总量归因对照不重复施加节奏，不能单独晋升。',
      evaluation='1300期，2025-09-05收盘分982和318期。连续不重开，分段重置峰值。名义集中度沿用J17。窗口首尾126/252、年撤销与13段逐段及前三交叉重新成交、第三仓5种替换、同预留现金、同行情按平均总敞口减高侧并计再平衡费、延迟1日、薄成交、5bp、减半减仓与换仓积压、94期4本金。局部13项和累计族6/8块PBO及DSR。自631起每126期隔1日扩展及504滚动选J01或三个主规格。不计独立前瞻。')
    return p
def control(c):
    ds,b,z,o,S,X,B,sc=inputs(c)
    assert ds==du.dates
    ref=readw(home,c,'dyn25')
    res={'dyn25':ref,j17:readw(prior17.root,c,j17),cash0:z}
    stats={}
    l=np.flatnonzero(np.isfinite(X[:,3]))[0]
    for k,p in settings.items():
        n=p['n'];method=p['method']
        if method=='same':
            amount=stats[focus][:,1];w=z.copy()
            for i in np.flatnonzero(amount>0):
                u=b[i,1:4];own,rel=S[i,1:].T
                strength=u*np.maximum([rel[0],own[1],min(own[2],rel[2])],0.)
                if abs(b[i,3]-o[i,3])>1.e-12:strength[2]=0.
                w[i,1:4]+=math20.bounded(amount[i],strength,(1.35*u-z[i,1:4]).clip(0))
            stats[k]=stats[focus].copy()
        else:
            w,t=math20.allocate(b,z,o,S,X,B,sc,n,method,982);stats[k]=t
            stop=1099
            u,_=math20.allocate(b[:stop],z[:stop],o[:stop],S[:stop],X[:stop-1],B[:stop-1],sc[:stop],n,method,982)
            np.testing.assert_array_equal(u,w[:stop])
        w[:n]=ref[:n];w[982:max(982,l+n)]=ref[982:max(982,l+n)]
        res[k]=w
        assert np.all(w[b==0]==0) and np.all(w[:,1:4].sum(1)<=b[:,1:4].sum(1)+1.e-10)
    np.testing.assert_allclose(res[family[-1]].sum(1),res[focus].sum(1),atol=1.e-10)
    store(root/(c+'_risk.npz'),keys=family,features=np.stack([stats[k] for k in family[:-1]]+[np.zeros_like(stats[focus])]),firstH=l,dates=ds)
    return res
def prepare():
    state=baseline.prepare()
    for c in cost:du.control[c]=control(c)
    state['control']=du.control
    return state
def job(t):
    c,k,sc=t
    y=engine(*t);coin=y.source['coinp']
    np.testing.assert_allclose(coin.sum(1),y.source['legs'][:,0],atol=1.e-5,rtol=0)
    row,paths,tr=locally(prior17.job,engine=lambda *a:y,primary=[None,None],probe=probe)(t)
    if k in controls20 and (sc=='normal'or k!=cash0):
        meta=data(prior17.root,'metrics')
        ix=next(i for i,q in enumerate(meta)if (q['key'],q['cost'],q['scenario'])==(k,c,sc))
        with np.load(prior17.root/'paths.npz')as v:
            np.testing.assert_array_equal(paths[0],v['nav'][ix])
            np.testing.assert_array_equal(paths[1],v['cal'][ix])
    return row,paths+(coin,),tr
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
        store(root/'paths.npz',dates=du.dates,**{n:np.stack([q[1][i]for q in res])for i,n in enumerate(['nav','cal','gross','legs','reserve','exp','turn','held','intent','coin_turn','coinp'])})
        finish(root,dict(paths=len(res),forward=0));print(verified(root))
if __name__=='__main__':run()
