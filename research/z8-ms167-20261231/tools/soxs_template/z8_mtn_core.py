"""MS167-169, isolated research harness for changes in the common enhancement ceiling."""
from .z8_mtm_rounds_r1 import *
from . import z8_mtm_audit as priorM,z8_mte_model as splitM
from .z8_mtn_model import Limit,in_units,request
from functools import lru_cache
home=R/'z8-ms167-169_20261231';cat=R.parent/'backtest_catalog'/home.name
planN=home/'00-protocol';rounds=[home/i for i in ['01-raise','02-conditions','03-lean']]
pressureN=home/'04-stress';checksN=home/'05-replay';statsN=home/'06-metrics';auditN=home/'07-audit'
trials=['167A','167B','167K','168C','168R','169S','169L']
groupsN=[trials[:3],trials[3:5],trials[5:]]
nears={'169N1':.75,'169N2':1.25}
idsN={q:diag(q)for q in [*trials,*nears,*[k+'-risk' for k in trials],'169expand','169roll','169May','169both','167check',*[f'169E{i:02}' for i in range(1,15)],'main1','main3','stress1','stress3']}
pin='599c37b4e02462f5d40f7612753d82f89630ce8ad920da1b5e48d014b15e64be'
def freeze(p,title,parents,detail):
    p.mkdir(exist_ok=True,parents=True)
    src={f.name:digest(f)for pat in ('z8_mtn_*.py','z8_mtm_*.py','z8_ms157t_*.py','z8_mtl_*.py','z8_mtk_*.py','z8_mtj_*.py','z8_msv_ledger_r1.py','z8_jlr_combined.py','z8_msy_math.py','weather_v3_partial_short.py','weather_v3_limit_short.py') for f in Path(__file__).parent.glob(pat)}
    src.update(read(lastReview.verdictdir/'protocol.json')['data_visibility']['code'])
    svsrc={f:digest(build.m.srcdir.parent/f) for f in ['z8-sv43-r-20261229/run43b.py','z8-sv43-r-20261229/state43.py','z8-sv37-20261228/replay37.py','z8-sv31-20261227/replay31.py','z8-sv25-20261227/lean.py','z8-sv13-20261227/model.py']}
    z.freeze(p,dict(strategy_id='Z8.MS'+title,strategy_version='0.1.0',baseline=appointed.ID,controls=refs4,variants=idsN,capital=S,costs=dict(main=.001,stress=.003),
        windows={k:[dates[l],dates[r],r-l]for k,(l,r)in segments.items()},parameters=dict(protocol=standard,detail=detail),
        data_visibility=dict(inputs={str(v.relative_to(R)):z.verify(v)for v in parents},code=src,semi=svsrc,clock='纽约共同日线与UTC20原时钟。已完成的短模块模拟成交和截止当日的价格状态用于收盘决策，下一窗口执行。成交时间不用作入场点。首109期保持代理，执行段1300期。'),
        execution='固定75,000 U执行，日净收益复合。主压两档与原费用、资金费、调拨、在途、半导体借贷、保护时钟。SV44-live 内层三本重演，外层 plainStep 随其净值重算。冻结上游份额和基础授权，沿用MS129E组合审批及持有资格分离，保持加密和第三仓规则。',
        scoring='等风险匹配和双成本共同收盘较低Calmar。日历回撤含周末。等名义仅归因，独立前瞻不是门槛，所有样本已见，无自动晋升或交易。'))
def finish(p,**kw):
    z.finish(p,dict(orders=False,production=False,forward=0,**kw))
    out=cat/p.name/'backtest_record.json';out.parent.mkdir(parents=True,exist_ok=True)
    z.write_frozen(out,dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=z.verify(p))))
    print('sealed',p.name,flush=True)
def check(p):
    if not(p/'results.json').exists():return False
    meta=read(p/'protocol.json')['data_visibility']
    for f,h in meta['semi'].items():assert digest(build.m.srcdir.parent/f)==h
    for f,h in meta['code'].items():assert digest(Path(__file__).with_name(f))==h,f
    for f,h in meta['inputs'].items():assert z.verify(R/f)==h,f
    assert read(cat/p.name/'backtest_record.json')['artifacts_sha256']==dict(protocol=digest(p/'protocol.json'),results=z.verify(p))
    return True
def failed(p,e):
    import traceback
    if not(p/'results.json').exists():z.write_frozen(p/'failed_run.json',dict(protocol_sha256=digest(p/'protocol.json'),error=traceback.format_exc()[-2600:]))





def end(p,review,**extra):
    finish(p,review=review,**extra)



def basic(c,k=B,sc='normal'):
    return stressL.various(c,k,sc,'raw') if k!='E' else stressL.stressbase.case(c,k,sc)

def pathN(k):return rounds[next(i for i,g in enumerate(groupsN) if k in g)]
def elected():return [read(t/'results.json')['results']['selected']for t in rounds if (t/'results.json').exists()]
def spec(k):
    if k==B:return Limit()
    return Limit(**read(pathN(k)/'protocol.json')['parameters']['detail']['spec'][k])
def setup(n):
    if n==0:return dict(zip(groupsN[0],[Limit(.25),Limit(.35),Limit(.15,'demand',1.15)]))
    size0=spec(elected()[0]).cap
    return {k:Limit(size0,mode)for k,mode in zip(groupsN[n],('confirm','room') if n==1 else ('simple','single'))}
def officialM(c):return sleeve(staged,c,B)
def pathM(c,k):
    if k in ctrl:return read_fixed(c,k,'raw')
    return load(file(pathN(k),c,k,'raw'))

def replayN(c,key,spec0,inner,scale=None,sc='normal',minute=True,route=None):
    scale=spec0.scale if scale is None else scale
    seq=route if route is not None else [spec0]*1300
    assert len(seq)==1300
    parent=F.cfg('129E')
    path=[replace(parent,enhancement=(x.cap,x.mode))for x in seq]
    callsM=[]
    def alloc(pair,r,gross):
        result=in_units(pair,r,gross)
        callsM.append((pair,tuple(result)))
        return result
    w=inner['w'];u=inner['ret'];fields=a.pack(c);calls=[0,0,0]
    def inp(cost):
        assert cost==c;calls[0]+=1
        return dict(fields,vplainStep=inner['brake'])
    def leg(cost,v):
        assert cost==c and v=='live';calls[1]+=1
        return w.copy(),u.copy()
    def parts(cost,panel):
        assert cost==c and panel=='late';calls[2]+=1
        return inner['parts'].copy()
    assert a.engine0.eng is build.m.eng
    with patch.object(splitM,'budget',alloc),patch.object(a,'entry',a.m.d.locally(a.entry,pack=inp)),patch.object(a.engine0.eng,'leg',leg),patch.object(a.adapter0,'components',parts):
        x,quotes,mm=F.simulate(c,key,parent,route=path,scene='normal'if sc=='omit'else sc,scale=scale,minute=minute,omit=sc=='omit')
    assert min(calls)>=1 and callsM,calls
    assert max(max(r[1])*.15-r[0][0]for r in callsM)<1.e-9
    assert np.max(x['approval'][:,11:13])<=1.+max(.15,max(u.cap for u in seq))+1.e-9
    np.testing.assert_array_equal(x['rights'][1:,:7],x['rights'][:-1,7:14])
    np.testing.assert_allclose(x['payout'][:,2],x['book'][:,2],atol=1.e-7)
    np.testing.assert_allclose(x['fee'].sum(1),x['book'][:,16],atol=1.e-7)
    return x,quotes,mm

def initial():
    if check(planN):return
    assert __debug__ and appointed.identity()['parameters']['scale']==1.075
    binding=priorM.cat/'MS166.binding.json'
    assert digest(binding)==pin
    parents=[]
    for name,h in read(binding)['seals'].items():
        p=priorM.home/name
        assert priorM.check(p) and z.verify(p)==h
        parents.append(p)
    support=[]
    for c in costs:
        x=pathM(c,B)
        for block in [0,1]:
            inc=x['approval'][:,11+block]-1.
            for edge in (.05,.10,.15):
                for hit in [True,False]:
                    ix=np.flatnonzero((inc>=edge-1.e-9)==hit)
                    support.append(dict(cost=c,core=['crypto','semi'][block],edge=edge,reached=int(hit),n=len(ix),pre=int(sum(ix<982)),post=int(sum(ix>=982)),groups=int(len(ix)>0)+int(sum(np.diff(ix)>21))))
    for a0 in (.2,.5,.75):
        for b0 in (.15,.5,.85):
            for model in [Limit(.35,m)for m in ('demand','room','confirm','simple','single')]:
                rr=np.array([a0,.5,b0]);gross=np.array([.25,.5])
                np.testing.assert_allclose(request(model,rr,gross),request(model,1.-rr,gross[::-1])[::-1])
    freeze(planN,'167-169-protocol',parents+[staged,priorM.last.pressure],dict(subject=appointed.ID,registration=digest(appointed.REC),previous=pin,support=support,
        premise='提高双核心可申请的增强上限，使获准的持续趋势有空间延续。若依赖均值杠杆、回撤变深、收益集中或弱化极端生存，否定增量。无新标的或信号时钟。所有历史已见。',
        changes='仅原本允许申请增强的收盘。单期倍率最多升5点、名义增加最多5点、回落最多10点的原速度和原强制收缩、85%增强压力、95%半导体、97.5%联合上限与应退预留、分档保证金不变。冻结半导体1.2/1.4、第三仓和加密原策略。按批准而非申请重算全部账本。首109期同一代理，后1300期执行。基准在每档成本要求逐字段复现。',
        family='167A/B 只将15%上限改成25/35%，沿用63/252及分歧按需求。167K 仅基础倍率1.075升至1.15，保留15%，是放大对照不参与决选。168C仅两票严格同向才增上限，分歧保留原额度。168R在新上限超出原15%的部分乘max(0,1-双核申请总绝对名义)，不提前释放现金。169S双票未严格同向不给增强，删按需分配；169L只看252票，平票均分。二三轮上限均固定为首轮两项优胜者。邻档取胜出超15%部分的0.75和1.25倍。',
        score='前922期截至2024-12-31。逐候选主压日净波动按高侧调低倍率配平，容限0.5%，最多四次割线，保留最低误差，绝不按收益挑倍率。逐轮先比原和匹配双档1.3压力超限日、匹配合格，再最大化配平较低共同收盘Calmar、原倍率较低Calmar及低索提诺。前两轮各取代表，第三轮之外保留两轮代表。允许简化版双档配平Calmar保留99.5%且年化至多降0.5点、回撤至多加深0.1点，优先169L和169S。若没有改善仍保留最高代表作反证。原倍率重大线两档增加20点年化或回撤降低5点。正式版本不变。',
        audit='z8-risk-review@1.1.0。代表与正式同条件常规、延后、加密半量、第三仓半量、换仓阻塞、去油。1.1/1.3/1.5倍原冲击，1.3含先买后卖与在途不得触线，1.5固定本金六项日期并集不多于正式。原和配平全窗、分段及留后双档年化和索提诺不降、回撤不升、Calmar严格改善。前期配平、等名义仅归因、不要求独立前瞻。按原14段逐段退回原版、两成本各撤最佳及前三。扩展和滚动504期隔21期每126期在六条新路径与正式之间按原双成本低Calmar重选，状态延续。历史666条加七项及两个邻档，按双档日收益联合去重，八块与六块PBO、DSR、126/252首尾与偏移、配对63/126期抽块各5000次、原分段及63期集中度。选择受历史与生存条件影响，家族PBO仅诊断。'))
    save(planN,'support',support)
    end(planN,'冻结上限、调节顺序、对照与全部负面检验。',selected=B)
