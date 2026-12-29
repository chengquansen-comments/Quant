from .z8_mh_source import *
from . import z8_mh_rules as rules
# Registered before P&L. All finite perturbations use existing clocks and ladders.
mods={'old':{},'up':dict(release='up'),'trend':dict(release='trend'),'rel':dict(release='relative'),
      'gear':dict(gear=True),'half':dict(pooling=.5),'max':dict(pooling=1.),'tilt':dict(n=10),
      'tilt5':dict(n=5),'tilt20':dict(n=20),'joint':dict(release='relative',pooling=.5),'jointT':dict(release='relative',pooling=.5,n=10)}
semi={'none':('none',3,.25),'fade':('fade',3,.25),'turn':('turn',3,.25),'turn2':('turn',2,.25),'turn5':('turn',5,.25)}
family=[('up','none'),('trend','none'),('rel','none'),('gear','none'),('half','none'),('max','none'),
        ('tilt','none'),('tilt5','none'),('tilt20','none'),('old','fade'),('old','turn'),
        ('old','turn2'),('old','turn5'),('joint','none'),('jointT','none'),('joint','turn'),('jointT','turn')]
parents=['07','10']
arms={p+'-'+str(i+1).zfill(2):(p,*t)for p in parents for i,t in enumerate(family)}
def vid(k):
    if k in arms:return 'Z8.MH'+k[-2:]+'-MX'+k[:2]+'@0.1.0'
    return z.ids[k]
alternatives={'01':['02','03'],'02':['01','03'],'03':['01','02'],'04':['05','06'],'05':['06','14'],'06':['05','14'],
    '07':['08','09'],'08':['07','09'],'09':['07','08'],'10':['11','13'],'11':['12','13'],'12':['11','13'],'13':['11','12'],
    '14':['03','05'],'15':['14','07'],'16':['14','11'],'17':['15','16']}
controls=['R','B','06','07','10','11']
ids={k:vid(k)for k in [*controls,*arms]}
primary=['07-14','10-14','07-16','10-16']
protocol=dict(mods=mods,semi=semi,family=arms,primary=primary,neighbors=alternatives,
    timing='加密采用JMS103历史许可范围与当前同一交易时钟。MX07与10保留其旧双币段，仅在原JMS103核里替换通用规则。对观察优先项另把同一核提前到双币期重算，防止把旧双币倾斜归功于新规则。V7从原有资产日收益可用的2021-10-06开始，先预热20期，不按币种数量开关。早109期代理保持原样，完整双币反证另行重放。',
    hypothesis='消除已结束的反转对回补的拖累。非活跃且上涨时按原1/8档恢复，分别测试自身20日线、相对BTC历史中位数、单日上涨。保护时钟、BTC与逐币上限继续生效。按两个最高合格需求计算被弱币稀释的可用额，按1/16分步允许一半或全部。上行波动倾斜保持原始加密总需求与BTC不变。V7方向效率放缓时限制风险，仓龄与新折扣取严，识别停顿与快速下行，已有义务持续占用。若只靠8月、5月或单次转折即否定。',
    selection='各母版单独以入篮后主压较低Calmar排序。展示原始最佳及约束内最佳。约束为入篮后两档终值和Calmar均胜本母版、R、JLR96，回撤不高于母版；全窗两档Calmar不低于母版，双币段不降。若无则保留母版。每个母版至多复核前两项。合并排行时相同经济路径不重复。另有反证不参与排名。',
    challenge='子段事件使用固定自然月并合并相邻同一季度；按原13个时段及109期另验全窗。最大与前三贡献段、2026年8月、5月、两月合并均报告，关键月及最优事件以母版替换原申请重放。对入围项做双成本等总名义重新成交、分仓线性匹配，延迟、半量、换仓受阻、去油和94期原生窗口。首尾126和252、时间扩展、六八块PBO、DSR，已见历史只作探索。禁止晋升。',
    monthly=[dates[AUG[0]],dates[AUG[1]],dates[MAY[0]],dates[MAY[1]]],failed_history='保留MX系列原PBO与正式验证状态',
    gates=dict(pbo=.20,dsr=.95,win=.60,best=.30,three=.60,near=.70,forward=0))
def calculate(opt,early=False):
    cycle,btc,feat=source();ds,opens=clocks(early)
    return dict(rules.decision(ds,cycle,btc,feat,opens,**opt))
def validate(opt,early,out):
    cycle,btc,feat=source();ds,opens=clocks(early)
    base=np.stack(list(out.values()))
    def fn(f,o,d=ds):
        return np.stack([x for _,x in rules.decision(d,cycle,btc,f,o,**opt)])
    err=0.
    for pm in permutations(range(len(feat))):
        y=fn([feat[i]for i in pm],[opens[i]for i in pm])
        err=max(err,float(abs(y[:,np.r_[0,1+np.argsort(pm)]]-base).max()))
    assert err<1.e-10
    for q,o in [(feat[0],'9999-12-31'),({},ds[0])]:
        more=fn(feat+[q],opens+[o])
        np.testing.assert_allclose(more[:,:-1],base,rtol=0,atol=1.e-10)
        assert not more[:,-1].any()
    cut=ds.index(dates[LAUNCH])
    np.testing.assert_allclose(fn(feat[:-1],opens[:-1])[:cut],base[:cut,:-1],atol=1e-10)
    assert not base[:cut,-1].any()
    assert np.isfinite(fn(feat[:1],opens[:1])).all()
    assert not fn(feat,['9999-12-31']*len(feat))[:,1:].any()
    d=ds[:ds.index('2026-08-01')]
    np.testing.assert_allclose(fn(feat,opens,d),base[:len(d)],atol=1e-10)
    return err
def prepare():
    check(A);lock(I,'protocol',protocol,[A,j.I,z.U,z.P],ids)
    ref=calculate({});previous=np.stack(list(ref.values()))
    evidence=[];arrays={c:{}for c in COST}
    for tag,opt in mods.items():
        out=calculate(opt);err=validate(opt,False,out)
        target=np.stack(list(out.values()))
        if tag.startswith('tilt'):
            np.testing.assert_allclose(target.sum(1),previous.sum(1),atol=1.e-10)
            np.testing.assert_allclose(target[:,0],previous[:,0],atol=1.e-10)
        for c in COST:
            w=j.t.make(c,{d:(v,)for d,v in out.items()},982)
            base=eng.inp(c)['clip']
            if tag=='old':np.testing.assert_array_equal(w,base)
            assert np.array_equal(w[:982],base[:982])
            if tag.startswith('tilt'):
                np.testing.assert_allclose(w.sum(1),base.sum(1),atol=1.e-10)
                np.testing.assert_allclose(w[:,0],base[:,0],atol=1.e-10)
            arrays[c][tag]=w
            changed=abs(w[:-1]-base[:-1]).max(1)>1.e-10
            evidence.append(dict(key=tag,cost=c,n=int(sum(changed)),episodes=runs(changed),perm=err,
                afterAug=int(sum(changed[AUG[1]-CUT:])),aug=int(sum(changed[AUG[0]-CUT:AUG[1]-CUT]))))
        print(tag,flush=True)
    for c in COST:
        nav=market(c)['x'][:,0]
        for k,p in semi.items():
            values=rules.fading(nav,*p)
            np.testing.assert_array_equal(values[:1150],rules.fading(nav[:1150],*p))
            arrays[c]['v_'+k]=values
        store(I/(c+'.npz'),**arrays[c])
    tab(I/'coverage.csv',evidence)
    seal(I,methods=len(arms))
if __name__=='__main__':
    try:prepare()
    except Exception as e:fail(I,e);raise
