"""Frozen design MS01–MS12. Validation only. No production or account writes."""
from . import z8_mh_audit_r1 as h,z8_ms_kernel as slim
from .z8_mh_source import (np,Path,ROOT,json,sys,atomic_write,writer,read_json,digest,verify,freeze,finish,tab,fail,rec,
    z,eng,j,rt,COST,N,CUT,LAUNCH,days,dates,spans,blocks,S,a,api,m,rb,lru_cache,permutations,ProcessPoolExecutor,pressure28)
import math,time,inspect
X=ROOT/'z8-ms01-12_20261229'
D=X/'01-contract';P=X/'02-pairs';U=X/'03-tests';Q=X/'04-audit'
CAT=ROOT.parent/'backtest_catalog'/X.name
WX=ROOT/'z8-wx02-cycle_20261226'
BINDING='6f2fd44076378408eff35de5c5753598699725c6bcecc1797bcac43e6e3c50fe'
hosts={'A':'07-47','B':'10-50'}
aliases={'A':'01','B':'02'}
scenes=['normal','single','half','stuck','half3','exOil','native']
# 03 to 12 are deletion tests. No tuning across parameter grids.
rules={
 '03':dict(pool='step'),'04':dict(rank=True),'05':dict(pool='none'),'06':dict(pool='none',rank=True),
 '07':dict(own=True),'08':dict(gate='off'),'09':dict(gate='ten'),'10':dict(gate='step'),
 '11':dict(own=True,pool='none',rank=True),'12':dict(tilt=False)}
variants={aliases[k]:dict(host=k)for k in hosts}
for tag,params in rules.items():
    for k in hosts:
        if tag=='12'and k=='A':continue
        variants[tag+k]=dict(host=k,**params)
names={k:'Z8.MS'+k+'@0.1.0'for k in variants}
baseline={k:h.allnames[v]for k,v in hosts.items()}|{'R':h.reg.ID,'JLR96':h.old.ID}
description={'01':'MH47 等价精简','02':'MH50 等价精简','03':'恢复额度只留一档，取消积累状态','04':'防守统一用已有相对分位，取消40日预算因子','05':'整项删除额外恢复','06':'统一分位且取消额外恢复','07':'双币改自身审批，省去独立参考账本','08':'取消半导体附加减速保护','09':'半导体趋势与短波动共用10期','10':'半导体取消跨日减速记忆，限一档','11':'自身审批、统一分位、无额外恢复','12':'取消三币上行倾斜'}
peer={'03':['05','06'],'04':['06','11'],'05':['03','06'],'06':['04','05'],'07':['11','06'],
      '08':['09','10'],'09':['08','10'],'10':['08','09'],'11':['06','07'],'12':['03','05']}
def start(d,tag,detail,parents):
    d.mkdir(exist_ok=True,parents=True)
    prev={x.relative_to(ROOT).as_posix():verify(x)for x in parents}
    scripts={p.name:digest(p) for p in Path(__file__).parent.glob('z8_ms_*.py')}
    p=dict(strategy_id='Z8.MS-'+tag,strategy_version='0.1.0',controls=baseline,baseline=h.old.ID,variants=names,capital=75000,costs=dict(main=.001,stress=.003),
        windows={q:[dates[l],dates[r],r-l]for q,(l,r)in spans.items()},execution='沿用MH日级许可与原收盘、北京08加密模拟及第三仓次开。早109期复用原代理，2021-10-06衔接完整成交账本，1,300期含资金费、成交限额、旧仓与压力许可。独立原生重开94期，分钟仅撮合估值。固定7.5万U规模，逐期指数复利。',
        data_visibility=dict(parents=prev,script=scripts,prior=BINDING,window='z8-window@1.0.0'),
        parameters=dict(variants=variants,descriptions=description,related=peer,cases=scenes,events=blocks,detail=detail,
         thesis='保留收益回撤优先于少几个信号。现有趋势与逆转状态互斥，零信用和未用分支可删除。经济删减若改变库存或稀疏保护，必须重算整条收益。用同一批已见行情反驳过拟合，不追加参数补救。',
         acceptance='等价只认两成本七情景逐字段完全一致，不计为增益路径。经济版本逐一对各自MH母版检查全窗、入篮前、入篮后双成本净年化、共同收盘Calmar不降、日历最大回撤不加深，容差1e-10。额外单列20%次数与天数、土金水恶化。全通过时先取删项多者；无则只列各组最接近反例。禁止晋升。'),
        scoring='主压较低Calmar。经济优先项按通过约束数、删项数、较低全窗Calmar、编号决胜；全族6/8块PBO与DSR继承既有同窗路径，合并季度和4至8月连段、最佳和前三撤回、同平均名义重演、延迟、原生和部分成交。126、252首尾非重叠检验，首504期隔一期后每126期按冻结规则滚动。独立前瞻零，遵循z2-robustness@1.0.0。五行只分项复核，时钟为5/21、21/63、42/126。')
    freeze(d,p)
def done(d,**v):
    finish(d,dict(**v,orders=False,forward=0,promoted=False))
    print(d.name,verify(d),flush=True)
def check(d):
    for n,x in read_json(d/'protocol.json')['data_visibility']['script'].items():assert digest(Path(__file__).with_name(n))==x
    return verify(d)
def args(k):
    v=variants[k]
    return dict(pool=v.get('pool','half'),rank=v.get('rank',False),tilt=v.get('tilt',v['host']=='B'))
def conditions(k,early=False):
    cycle,btc,feed=h.source()
    dates0,opens=h.clocks(early)
    opts=args(k)
    selected={'ready','price','vol','sigma','alarm','below','recovered','above','breakout','divergence','weak','broken','inside','direction','absolute','rel','edge','rank10'}
    if not opts['rank']:selected.add('gear')
    if opts['tilt']:selected.add('up10')
    features=[{d:{name:q[name]for name in selected}for d,q in f.items()}for f in feed]
    return dates0,opens,cycle,btc,features,opts
def generate(k,early=False):
    ds,opening,state,btc,series,opt=conditions(k,early)
    return dict(slim.decisions(ds,state,btc,series,opening,**opt))
def contract():
    assert digest(h.C/'MH.binding.json')==BINDING
    evidence=read_json(h.C/'MH.binding.json')
    for name,x in evidence['seals'].items():assert h.check(h.H/name)==x
    assert verify(WX)=='5c3e77e6cd3ba7d54c44ddc5639e3ff61b9c17ab5123aa7bbc9ae81309a3359c'
    h.reg.identity();h.old.identity()
    start(D,'design','核实两版日线核与V7时钟，替换策略前必须逐项对齐。已见的删项与等价路径不重复计为支持。',[WX,h.J,h.K,h.T,h.I,z.P,z.U])
    feats={};evidence=[];assets=list(j.t.assets)
    for k in variants:
        key=tuple(args(k).values())
        if key in feats:continue
        ds,opening,state,btc,series,opt=conditions(k)
        def calc(f,o,seq=ds):
            return np.stack([y for _,y in slim.decisions(seq,state,btc,f,o,**opt)])
        val=calc(series,opening);assert np.isfinite(val).all()
        ix=ds.index('2025-09-05')
        assert not val[:ix,3].any()
        np.testing.assert_allclose(calc(series[:-1],opening[:-1])[:ix],val[:ix,:3],atol=1.e-11)
        assert calc([],[]).shape==(len(ds),1)
        assert np.isfinite(calc(series[:1],opening[:1])).all()
        for f,o in [({},opening[0]),(series[0],'9999-12-31')]:
            y=calc(series+[f],opening+[o]);assert not y[:,-1].any()
            np.testing.assert_allclose(y[:,:-1],val,rtol=0,atol=1.e-11)
        err=0.
        for p in permutations(range(len(series))):
            y=calc([series[i]for i in p],[opening[i]for i in p])[:,np.r_[0,1+np.argsort(p)]]
            err=max(err,float(np.max(abs(val-y))))
        assert err<1.e-10
        for end in ['2025-09-05','2026-05-17','2026-08-01']:
            q=ds.index(end)
            np.testing.assert_array_equal(val[:q],calc(series,opening,ds[:q]))
        if k in ('01','02'):
            check0=h.calculate(h.config0(hosts[variants[k]['host']]))
            np.testing.assert_array_equal(val,np.stack(list(check0.values())))
        feats[key]=dict(zip(ds,[(u,)for u in val]))
        evidence.append(dict(first=k,tilt=opt['tilt'],rank=opt['rank'],pool=opt['pool'],maxPermutationError=err,daily=len(ds)))
    tab(D/'member-tests.csv',evidence)
    for c in COST:
        x={};nav=h.market(c)['x'][:,0]
        for mode in ['original','step','ten','off']:
            v=slim.brake(nav,mode);x['v'+mode]=v
            np.testing.assert_array_equal(v[:1100],slim.brake(nav[:1100],mode))
            if mode=='original':np.testing.assert_array_equal(v,h.security(c,'07-47')[1])
        for k in variants:
            w=j.t.make(c,feats[tuple(args(k).values())],982)
            x[k]=w
            if k in ('01','02'):np.testing.assert_array_equal(w,h.request(c,hosts[variants[k]['host']]))
        h.store(D/f'{c}.npz',**x)
    done(D,features=len(feats),equivalentInputs=4,permutations=6)
if __name__=='__main__':
    try:contract()
    except Exception as e:fail(D,e);raise
