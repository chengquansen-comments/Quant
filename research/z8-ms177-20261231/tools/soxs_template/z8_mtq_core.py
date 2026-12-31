"""MS177-179. Research only. Keep real inventory, unfilled obligations and all funding entries."""
from .z8_mto_audit_r4 import *
from . import z8_mtp_audit as prevP,z8_mto_audit_r4 as prevO
from .z8_mtq_model import RuleQ,Budget,full as desiredQ
from .z8_ms109b_review import risk_fn
import inspect
home=R/'z8-ms177-179_20261231';cat=R.parent/'backtest_catalog'/home.name
planN=home/'00-protocol';rounds=[home/i for i in ['01-release','02-pool','03-slim']]
pressureN=home/'04-stress';checksN=home/'05-replay';statsN=home/'06-metrics';auditN=home/'07-audit'
lagQ=home/'04b-slow';priorSlow=prevO.home/'00b-settlement'
trials=['177L','177C','178D','178P','179X','179S']
groupsN=[trials[:2],trials[2:4],trials[4:]]
nears={'179N1':.75,'179N2':1.25}
refs4={B:appointed.ID,P:diag(P)}
idsN={q:diag(q)for q in [*trials,*nears,*[k+'-risk'for k in trials],'179expand','179roll','179May','177check','177slow','177buy','177split',*[f'179E{i:02}'for i in range(1,15)],'main1','main3','stress1','stress3']}
pin='ba219e0e1e47ffc8221db4cc5412c7125ed5974e5bd94b905335b1fae6032be7'
def freeze(p,title,parents,detail):
    p.mkdir(exist_ok=True,parents=True)
    src={f.name:digest(f)for pat in ('z8_mtq_*.py','z8_mtp_*.py','z8_mto_*.py','z8_mtn_*.py','z8_mtm_*.py','z8_ms157t_*.py','z8_mtl_*.py','z8_mtk_*.py','z8_mtj_*.py','z8_msv_ledger_r1.py','z8_jlr_combined.py','z8_msy_math.py','weather_v3_partial_short.py','weather_v3_limit_short.py') for f in Path(__file__).parent.glob(pat)}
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
    if k==B:return RuleQ()
    if k==P:return RuleQ('confirm',cap=.25)
    return RuleQ(**read(pathN(k)/'protocol.json')['parameters']['detail']['spec'][k])

def setup(n):
    return {k:RuleQ(mode,.25)for k,mode in zip(groupsN[n],[('legacy','exit'),('reduce','pool'),('simple','direct')][n])}
def pathM(c,k):return priorN.pathM(c,k)if k in ctrl else load(file(pathN(k),c,k,'raw'))
@lru_cache(2)
def votes(c):
    f=load(support/(c+'.npz'));assert list(f['dates'])==list(dates[cut:-1])
    return f['vote']
def replayN(c,key,spec0,inner,scale=None,sc='normal',minute=True,route=None):
    scale=spec0.scale if scale is None else scale
    seq=route if route is not None else [spec0]*1300
    assert len(seq)==1300
    parent=F.cfg('129E')
    path=[replace(parent,enhancement=(i,x.mode,x.cap))for i,x in enumerate(seq)]
    callsM=[];ratios=votes(c)

    log=np.zeros((1300,23))
    price=risk_fn(S)
    def alloc(pair,r,gross):
        i,mode,cap=pair
        if i:np.testing.assert_allclose(r,ratios[i],atol=1.e-10,rtol=0.)
        result=priorN.in_units((cap,'demand'if mode=='base'else 'confirm'),r,gross)
        callsM.append((cap,tuple(result)))
        log[i,0:3]=[1.,*(.15*result)]
        return result
    class Recall(F.Combined):
        def start(self,b):
            super().start(b)
            self.budget=Budget(price)
            self.previous=np.zeros(2)
        def eligibility(self,i,late,common,carry,gate,prior,goal,reserve,original):
            s0=seq[i]
            bid=desiredQ(s0,ratios[i],np.asarray([sum(abs(common[:4])),sum(abs(common[4:]))]))
            here=self.previous if late else bid
            self.previous=bid
            self.budget.joint=False
            log[i,3:10]=[prior,goal,reserve,gate.owed,*here,0.]
            if s0.mode in ('base','confirm')or reserve<=1.e-10:
                return original
            # At a delayed decision the prior bid meets the current actual occupancy.
            net=getattr(gate,'net',np.zeros(3))
            add,audit0=self.budget.offer(s0,common,carry,gate.pos,gate.pending,net,gate.owed,prior,goal,reserve,here)
            log[i,9]=1.
            log[i,16:23]=audit0
            if not audit0[0]:return original
            return 1.+add
    oldhook=z.engine9.hooked
    hooked=[]
    def adapt(fn,source,layer):
        body=oldhook(fn,source,layer)
        if '        raw=bz.order(i,raw,old,recipe,cap)' in body:
            token="        desired=par['scale'][t0].copy() if t0>=0 else np.ones(2)"
            assert body.count(token)==1
            body=body.replace(token,token+"\n        desired=bz.policy.eligibility(i,late,common,carry/eq,gate,prior,deploy/eq,reserve,desired)")
            token='                if reserve>1.e-9 and (envelope.sum()*(1.-reserve)+reserve>.90+1.e-9):continue'
            assert body.count(token)==1
            body=body.replace(token,'                if not bz.policy.budget.admit(envelope,reserve):continue')
            hooked.append(1)
        return body
    original=z.engine9.Layer.execute
    def execute(self,i,eq,d,q,units,cl,op,sold,buys):
        # Same convention as the original half3, here isolate one side at the open.
        if sc in ('slow','entry','split'):
            for symbol in units:
                old=q.get(symbol,0.)
                if units[symbol]<old and sc in ('slow','split'):units[symbol]=.5*(old+units[symbol])
                elif units[symbol]>old:
                    if sc in ('slow','split') and sold>1.e-9:units[symbol]=old
                    elif sc in ('entry','split'):units[symbol]=.5*(old+units[symbol])
                if units[symbol]*op[symbol]<.01:units[symbol]=0.
        log[i,10:12]=[sold/eq,buys/eq]
        original(self,i,eq,d,q,units,cl,op,sold,buys)
        log[i,12:14]=[sum(max(0.,q.get(j,0.)-v)*op[j]for j,v in units.items())/eq,
                      sum(max(0.,v-q.get(j,0.))*op[j]for j,v in units.items())/eq]
    scene='normal' if sc in ('slow','entry','split','omit')else sc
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
    with patch.object(z.engine9,'hooked',adapt),patch.object(inspect.getmodule(F.simulate),'Combined',Recall),patch.object(z.engine9.Layer,'execute',execute),patch.object(splitM,'budget',alloc),patch.object(a,'entry',a.m.d.locally(a.entry,pack=inp)),patch.object(a.engine0.eng,'leg',leg),patch.object(a.adapter0,'components',parts):
        x,quotes,mm=F.simulate(c,key,parent,route=path,scene=scene,scale=scale,minute=minute,omit=sc=='omit')
    assert min(calls)>=1 and callsM,calls
    assert max(max(r[1])*.15-r[0]for r in callsM)<1.e-9
    assert np.max(x['approval'][:,11:13])<=1.+max(.15,max(u.cap for u in seq))+1.e-9
    np.testing.assert_array_equal(x['rights'][1:,:7],x['rights'][:-1,7:14])
    np.testing.assert_allclose(x['payout'][:,2],x['book'][:,2],atol=1.e-7)
    np.testing.assert_allclose(x['fee'].sum(1),x['book'][:,16],atol=1.e-7)
    assert hooked
    np.testing.assert_allclose(log[:,3],x['prior'],atol=1.e-8)
    np.testing.assert_allclose(log[:,5],x['book'][:,4]/S,atol=1.e-8)
    np.testing.assert_allclose(log[:,6],x['decision'][:,22],atol=1.e-8)
    x['recordQ']=log
    return x,quotes,mm



def initial():
    if check(planN):return
    assert __debug__ and appointed.identity()['parameters']['scale']==1.075
    f=prevP.cat/'MS176.binding.json';assert digest(f)==pin
    pp=[]
    for name,h in read(f)['seals'].items():
        p=prevP.home/name
        assert prevP.check(p) and z.verify(p)==h
        pp.append(p)
    counts=[]
    for c in costs:
        for mode,path0 in [('normal',file(parentDir,c,P,'raw')),('slow',file(priorSlow,c,P,'slow')),('half3',file(refdir,c,P,'half3'))]:
            x=load(path0);old=x['prior'];goal=x['third'];reserve=x['room'][:,4]
            for tag,mask in [('free',reserve<=1.e-10),('exit',(old>1.e-10)&(goal<=1.e-10)),('active',goal>1.e-10),('debt',old>goal+1.e-10),('over90',np.abs(x['rights'][:,7:14]).sum(1)+reserve>.9)]:
                ix=np.flatnonzero(mask)
                counts.append(dict(cost=c,scene=mode,tag=tag,n=len(ix),pre=int(sum(ix<982)),post=int(sum(ix>=982)),clusters=int(len(ix)>0)+int(sum(np.diff(ix)>21))))
    freeze(planN,'177-179-plan',pp+[priorSlow,refdir,parentDir,staged,support],dict(subject=diag(P),official=appointed.ID,registration=digest(appointed.REC),previous=pin,support=counts,
        hypothesis='未平余量可能很小却长期封锁核心增强。旧仓及在途必须计足，未交割卖单不给本金。若真实重叠压力、常规回撤或主动第三仓期间损失超过回收好处，否定。第三仓原选标与申请不变，双核原加密及半导体目标、首次增强与审批原样，复核两个基准。绝无微量豁免。历史已经观察过。',
        family='MS177L 仅持有待退库存且第三仓目标为零时，以第三仓实际压力占双核原增强请求增量压力的比例连续扣减，保留有钱占用时90%名义约束。177C 同一折扣，待退阶段改用含持仓、在途、未付义务的三仓1.3倍压力不超过85%代替该二元名义闸。178D 在第三仓目标低于旧仓时共享85%风险余额，178P 扩展到所有有预留期，按剩余容量占全额增强所需压力的比例连续给额度，不把同一第三仓重复收费。179X 限待清仓，179S 覆盖所有预留，不先折扣，直接用原四级容量与同一85%联合压力。所有方案保留原增强1.1冲击85%检查、半导体95%、联合97.5%扣应退、真实本金、每期5点和原有退出与恢复。一个版本只替换申请和重叠检查，无第三仓预留时沿用原版；无额外口径修改。',
        selection='前922期截至2024年末，按每档共同日净波动标准差配平到正式MS157T，较高一侧下调，误差在0.5%内不调，否则最多4次迭代，误差最小选择。母版沿用原归档同标尺。原和配平各自重放正常及第三仓只卖半量。每轮最少训练超限日、配平合格优先，再比正常及卖出半量相对同条件正式版四项Calmar比值的最小值，然后比较正常等风险低Calmar、原低Calmar、等风险低索提诺。前两轮各取代表，第三轮并列两位及两项简化。若同风险级别，简化同时在双档正常与卖半量Calmar保留99.5%，原及配平年化至多降0.5点、回撤最多深0.1点，优先179S再179X。锁定后不依据留后重选。',
        pressure='所有方案正常与卖出半量两种环境，入选额外完整六场景、仅慢买、增强买入先行、极端冲击1.1/1.3/1.5。原半量为卖半时不提前部署，只有买单时买半，退单义务连日保留。按85%联审批时使用当时持仓、净结转与在途、第三仓跨工具各腿最大占用，不提前计退出。1.3倍不得有缺口，1.5倍六项固定本金不多于正式，另列单侧。保留同预留、同名义静态归因误差，不作为否决。按已知调拨后真实剩余权益计量。',
        audit='两基准对照。全期、前后及留后487期配平、原倍率同窗年化及索提诺不降、最大回撤不深、双成本Calmar提高。首尾126/252、各偏移、年度、14段撤回、最大和前三各成本交叉撤回、63/126期同步抽块5000次。邻域只动增强增量为0.75、1.25倍。按时间滚动和扩展，起始504期隔21期，每126期重选六项与两基准的原低Calmar并连续执行。历史699条完整可比路径、六项与两邻档共同去重，PBO六八块与DSR；原重大线两档年化增20点或回撤降低5点。独立前瞻与等名义不作门槛。冻结同时声明：只改善压力模拟不能抵消常规收益回撤恶化，保留全部失败项，无自动晋升。'))
    save(planN,'support',counts)
    end(planN,'冻结三轮与反证。',selected=P)
