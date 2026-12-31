"""MS180-183: adaptive ceiling trials on three fixed approval rules."""
from .z8_mtq_train import *
from . import z8_mtq_train as priorQ,z8_mtq_audit as familyQ,z8_mtr_model as methodR
from .z8_mtr_model import LimitR
home=R/'z8-ms180-183_20261231';cat=R.parent/'backtest_catalog'/home.name
planN=home/'00-protocol';rounds=[home/n for n in ['01-discount','02-reduce','03-exit','04-lean']]
pressureN=home/'05-stress';checksN=home/'06-replay';statsN=home/'07-metrics';auditN=home/'08-audit'
lagR=home/'04b-slow'
anchors=['177C','178D','179X']
codes=['180C','181D','182X']
controls=[B,P,*anchors]
shortlist=['183V','183X','183U']
nears={'183N1':-.025,'183N2':.025}
refs4={k:diag(k)for k in controls};refs4[B]=appointed.ID
def tag(n,lev):return codes[n]+'-'+str(lev)
idsN={k:diag(k)for k in [*shortlist,*nears,'183expand','183roll','183May',*[f'183E{i:02}'for i in range(1,15)],'main1','main3','stress1','stress3']}
pin='92639b0e719f0824257a6fce3d93429bceb0a6d5c3e43d9e68f11b13835c6f35'
def freeze(p,title,parents,detail):
    p.mkdir(exist_ok=True,parents=True)
    src={f.name:digest(f)for pat in ('z8_mtr_*.py','z8_mtq_*.py','z8_mtp_*.py','z8_mto_*.py','z8_mtn_*.py','z8_mtm_*.py','z8_ms157t_*.py','z8_mtl_*.py','z8_mtk_*.py','z8_mtj_*.py','z8_msv_ledger_r1.py','z8_jlr_combined.py','z8_msy_math.py','weather_v3_partial_short.py','weather_v3_limit_short.py') for f in Path(__file__).parent.glob(pat)}
    src.update(read(lastReview.verdictdir/'protocol.json')['data_visibility']['code'])
    svsrc={f:digest(build.m.srcdir.parent/f) for f in ['z8-sv43-r-20261229/run43b.py','z8-sv43-r-20261229/state43.py','z8-sv37-20261228/replay37.py','z8-sv31-20261227/replay31.py','z8-sv25-20261227/lean.py','z8-sv13-20261227/model.py']}
    z.freeze(p,dict(strategy_id='Z8.MS'+title,strategy_version='0.1.0',baseline=appointed.ID,controls=refs4,variants=idsN|detail.get('ids',{}),capital=S,costs=dict(main=.001,stress=.003),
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


def directory(n,lev):return home/f'{n+1:02}-rung-{lev:03}'
def pathN(k):
    if k in anchors:return priorQ.pathN(k)
    if k in shortlist:return rounds[3]
    return directory(codes.index(k[:4]),int(k[5:]))
def spec(k):
    if k in controls:return LimitR(**asdict(priorQ.spec(k)))
    if k in shortlist:return LimitR(**read(rounds[3]/'protocol.json')['parameters']['detail']['spec'][k])
    return replace(spec(anchors[codes.index(k[:4])]),cap=int(k[5:])/100.)
def elected():return [read(d/'results.json')['results']['selected']for d in rounds if (d/'results.json').exists()]
def subject():return elected()[-1]
def rungkeys(n,allruns=True):
    return [r['key']for r in table(rounds[n],'frontier') if r['key']not in anchors and (allruns or int(r['eligible']))]
def variantsR(allruns=True):
    return sum([rungkeys(n,allruns)for n in range(3)],[])+shortlist
def pathM(c,k):return priorQ.pathM(c,k)if k in controls else load(file(pathN(k),c,k,'raw'))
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
        result=methodR.request(seq[i],r,gross)/.15 if seq[i].even else priorN.in_units((cap,'demand'if mode=='base'else 'confirm'),r,gross)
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
            bid=methodR.request(s0,ratios[i],np.asarray([sum(abs(common[:4])),sum(abs(common[4:]))]))
            here=self.previous if late else bid
            self.previous=bid
            self.budget.joint=False
            log[i,16:23]=0.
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
    f=priorQ.cat/'MS179.binding.json';assert digest(f)==pin
    pp=[]
    for n,h in read(f)['seals'].items():
        p=priorQ.home/n
        assert priorQ.check(p)and z.verify(p)==h
        pp.append(p)
    counts=[]
    for c in costs:
        for k in anchors:
            for sc in ['raw','slow']:
                x=load(file(pathN(k),c,k,sc))
                for j in (0,1):
                    rate=x['approval'][:,11+j]-1.
                    for line in (.15,.20,.25):
                        for above in (0,1):
                            ix=np.flatnonzero((rate>=line-1.e-10)==bool(above))
                            counts.append(dict(key=k,cost=c,series=sc,leg=j,threshold=line,reached=above,n=len(ix),dev=int(sum(ix<train-cut)),pre=int(sum(ix<982)),post=int(sum(ix>=982)),events=int(len(ix)>0)+int(sum(np.diff(ix)>21))))
    freeze(planN,'180-183-plan',pp+[parentDir,refdir,staged,priorSlow],dict(source=pin,selection='原倍率与等风险分列，开发期先冻结，不用全窗诊断更换候选。',targets=anchors,support=counts,
       premise='若额外趋势收益比回撤扩张更快，较低双成本Calmar应抬升。考察提高同向增强申请上限后的转折；若错失稳定性、压力超限、配平后增收消失或只依赖少数事件，则否定。信号时点、持有资格、第三仓真实义务、单次调速与压力硬限制不变。',
       ladder='MS180C承接MS177C退出连续折扣，MS181D承接MS178D缩减共用，MS182X承接MS179X仅清仓直接审批。25%起每档上调5点，按MS加族名和上限百分数独立编号，运行前逐档冻结。双票不一致仍15%，基础倍率1.075，每期增强增长不超过5点。至训练段原倍率和配平的低Calmar连续两档均无新高且全窗原倍率和配平也已出现连续两档无新高。两条停止时钟独立，一旦训练停止后续皆为事后诊断。训练时钟停止前不按全窗停。1300×5点为物理可达的绝对上界。先判定压力，再比较Calmar，压力超限仅作边界观测。',
       risk='前922期对正式MS157T以共同日净收益样本标准差等风险，误差容限0.5%，仅下调高侧，上限1.075下限0.80，最多4次割线接近，不用收益配平。后487期冻结，不重新调参。主线是正常训练段原和配平1.3倍超限日最少，再匹配合格，最高配平较低Calmar、原低Calmar及低索提诺。同分低杠杆优先。各轮单列含25%起点的最好版本并锁定最佳新增档用于挑战，即使不及原版也不改选。',
       simplify='三条最佳新增训练档中依顺序选前述评分最高者。MS183V仅取消分歧按申请名义分配，改各一半。MS183X仅采用清仓直接审批并去掉预折扣。MS183U同时简化。重复路径逐字段复核，不能多投票。安全和配平不弱且原、配平两档Calmar保留99.5%、年化至多降0.5点、回撤至多加深0.1点，则同水平先U再X再V。基础兼容测试不重复计入试验家族。',
       audit='2021年5月起完整组合和两段。保留MS168C、三母版及正式版。锁定代表的正常、延迟、加密半量、第三仓半量、换仓阻塞、去油、只慢退出、只慢买入，1.3无缺口、1.5六情景不多于正式版。各分支择定挑战档与精简版卖出半量分列。原及等风险双档Calmar高于正式、年化和索提诺不降，日历回撤不深。原重大线年化加20点或回撤降5点。原14段各自切回、交叉撤最佳及前三，另对比MS168C。原倍率强度邻档±2.5点。预先固定首个30、35两档与原三母版、两基准按时间扩展和滚动504隔21期每126期重选，保留真实模拟持仓。历史707路径加所有试验与邻档，主压收益联合去重，PBO六八块、DSR、集中度、126/252首尾、63/126期同步5000抽块。等名义只作归因，独立前瞻不作门槛，历史已见，无自动晋升。'))
    save(planN,'support',counts)
    end(planN,'冻结三条上限阶梯及一轮简化。',selected='challenge')
if __name__=='__main__':initial()
