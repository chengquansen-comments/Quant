"""MS184-187, research-only multiscale risk admission."""
import sys
sys.setrecursionlimit(max(sys.getrecursionlimit(),4500))
from .z8_mtr_train import *
from . import z8_mtr_train as priorR,z8_mtr_audit as familyR,z8_mts_model as policy
from .z8_mts_model import LimitS
home=R/'z8-ms184-187_20261231';cat=R.parent/'backtest_catalog'/home.name
planN=home/'00-plan';rounds=[home/n for n in ['01-earth','02-metal','03-fire','04-lean']]
pressureN=home/'05-stress';checksN=home/'06-replay';statsN=home/'07-metrics';auditN=home/'08-audit'
anchors=['177C','180C-30','180C-45']
controls=[B,P,*anchors];models=policy.family;groups=policy.groups
nears={'187N1':-.025,'187N2':.025}
refs4={k:diag(k)for k in controls};refs4[B]=appointed.ID
idsN={k:diag(k)for k in [*models,*[s+'-risk'for s in models],*nears,'187expand','187roll','187May',*[f'187E{i:02}'for i in range(1,15)],'main1','main3','stress1','stress3']}
pin='da49a1932d37662110f3e1b93daa253bd45f19d2c2ebefc1a540edeee521b53a'
marks=R/'z2-baseline-transfer-audit_20261219/ledger.json'
def freeze(p,title,parents,detail):
    p.mkdir(exist_ok=True,parents=True)
    src={f.name:digest(f)for pat in ('z8_mts_*.py','z8_mtr_*.py','z8_mtq_*.py','z8_mtp_*.py','z8_mto_*.py','z8_mtn_*.py','z8_mtm_*.py','z8_ms157t_*.py','z8_mtl_*.py','z8_mtk_*.py','z8_mtj_*.py','z8_msv_ledger_r1.py','z8_jlr_combined.py','z8_msy_math.py','weather_v3_partial_short.py','weather_v3_limit_short.py') for f in Path(__file__).parent.glob(pat)}
    src.update(read(lastReview.verdictdir/'protocol.json')['data_visibility']['code'])
    svsrc={f:digest(build.m.srcdir.parent/f) for f in ['z8-sv43-r-20261229/run43b.py','z8-sv43-r-20261229/state43.py','z8-sv37-20261228/replay37.py','z8-sv31-20261227/replay31.py','z8-sv25-20261227/lean.py','z8-sv13-20261227/model.py']}
    z.freeze(p,dict(strategy_id='Z8.MS'+title,strategy_version='0.1.0',baseline=appointed.ID,controls=refs4,variants=idsN|detail.get('ids',{}),capital=S,costs=dict(main=.001,stress=.003),
        windows={k:[dates[l],dates[r],r-l]for k,(l,r)in segments.items()},parameters=dict(protocol=standard,detail=detail),
        data_visibility=dict(originalMarks=digest(marks),inputs={str(v.relative_to(R)):z.verify(v)for v in parents},code=src,semi=svsrc,clock='纽约共同日线与UTC20原时钟。已完成的短模块模拟成交和截止当日的价格状态用于收盘决策，下一窗口执行。成交时间不用作入场点。首109期保持代理，执行段1300期。'),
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



def pathN(k):
    if k in controls:return priorR.pathN(k)
    return next(p for p,ks in zip(rounds,groups)if k in ks)
def spec(k):return LimitS(**asdict(priorR.spec(k)))if k in controls else models[k]
def elected():return [read(d/'results.json')['results']['selected']for d in rounds if (d/'results.json').exists()]
def subject():return elected()[-1]
def variantsR():return list(models)
def pathM(c,k):return priorR.pathM(c,k) if k in controls else load(file(pathN(k),c,k,'raw'))
@lru_cache(None)
def signs(c):
    assert digest(marks)=='3dc56096174bd7ea100336348c909eda6a5f0371287793adf8201a441f19be07'
    raw=read(marks)[c];ds=dates[cut:-1]
    v=policy.energy(raw,ds)
    for j in (99,520,812,1040):
        i=raw['sessions'].index(ds[j])+1
        np.testing.assert_array_equal(v[:j+1],policy.energy(dict(raw,marks=raw['marks'][:i]),ds[:j+1]))
    return v
def replayN(c,key,spec0,inner,scale=None,sc='normal',minute=True,route=None):
    scale=spec0.scale if scale is None else scale
    seq=route if route is not None else [spec0]*1300
    assert len(seq)==1300
    parent=F.cfg('129E')
    path=[replace(parent,enhancement=(i,x.mode,x.cap))for i,x in enumerate(seq)]
    callsM=[];ratios=votes(c)

    signals=signs(c)
    action=np.zeros((1300,14))
    log=np.zeros((1300,23))
    price=risk_fn(S)
    def alloc(pair,r,gross):
        i,mode,cap=pair
        if seq[i].rule:cap=.25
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
            b0=self.mother(i,late,common,carry,gate,prior,goal,reserve,original)
            j=i-int(late)
            self.limitS=None
            if j<0 or not seq[j].rule:return b0
            v=seq[j]
            if max(b0)<1.25-1.e-9 and 'E'not in v.rule and v.rule!='B':return b0
            room,pressure=policy.room(common,carry,gate.pos,gate.pending,getattr(gate,'net',np.zeros(3)),gate.owed,reserve,b0,price)
            out,info=policy.permit(v,ratios[j],signals[j],b0,room)
            if 'E'in v.rule or v.rule=='B':
                # Remove only the incremental privilege above 25% when actual room disappears.
                self.limitS=1.25+max(0.,v.cap-.25)*room
            action[i]=[*b0,*out,room,pressure,*info,self.limitS or 0.,0.,0.]
            return out
        def mother(self,i,late,common,carry,gate,prior,goal,reserve,original):
            s0=seq[i]
            bid=methodR.request(replace(s0,cap=.25) if s0.rule else s0,ratios[i],np.asarray([sum(abs(common[:4])),sum(abs(common[4:]))]))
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
            token='        allowed=np.minimum(1.,proposed)'
            assert body.count(token)==1
            body=body.replace(token,'        if bz.policy.limitS is not None:proposed=np.minimum(proposed,bz.policy.limitS)\n'+token)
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
    assert np.max(x['approval'][:,11:13])<=1.+max(.25,max(u.cap for u in seq))+1.e-9
    np.testing.assert_array_equal(x['rights'][1:,:7],x['rights'][:-1,7:14])
    np.testing.assert_allclose(x['payout'][:,2],x['book'][:,2],atol=1.e-7)
    np.testing.assert_allclose(x['fee'].sum(1),x['book'][:,16],atol=1.e-7)
    assert hooked
    np.testing.assert_allclose(log[:,3],x['prior'],atol=1.e-8)
    np.testing.assert_allclose(log[:,5],x['book'][:,4]/S,atol=1.e-8)
    np.testing.assert_allclose(log[:,6],x['decision'][:,22],atol=1.e-8)
    x['recordQ']=log
    action[:,12:14]=x['approval'][:,11:13]
    h=action[:,11]>0.
    assert np.all(action[h,12:14]<=action[h,11,None]+1.e-9)
    x['conditional']=action
    return x,quotes,mm




def initial():
    if check(planN):return
    assert __debug__ and appointed.identity()['parameters']['scale']==1.075
    f=priorR.cat/'MS183.binding.json';assert digest(f)==pin
    pp=[]
    for n,h in read(f)['seals'].items():
        p=priorR.home/n
        assert priorR.check(p)and z.verify(p)==h
        pp.append(p)
    for k in anchors:
        assert (priorQ if k==anchors[0] else priorR).check(pathN(k))
    counts=[];src=[]
    for c in costs:
        g=signs(c);r=votes(c)
        for j in range(2):
            same=np.min((r[:,::2]-.5)*(1-2*j),axis=1)>0
            for title,mask in [('both',np.min(g[:,1:,j],axis=1)>0),('positive',g[:,0,j]>0),('rising',g[:,0,j]>=np.maximum(0.,g[:,1,j]))]:
                for side in [0,1]:
                    idx=np.where(same&(mask==bool(side)))[0]
                    counts.append(dict(cost=c,leg=j,test=title,side=side,periods=len(idx),episodes=int(bool(len(idx)))+sum(np.diff(idx)>21),dev=sum(idx<train-cut),post=sum(idx>=982)))
            for i,row in enumerate(g[:,:,j]):src.append(dict(cost=c,leg=j,date=dates[cut+i],same=int(same[i]),vote63=r[i,0],vote252=r[i,-1],fast=row[0],mid=row[1],slow=row[2]))
    freeze(planN,'184-187-plan',pp+[pathN(anchors[0])],dict(source=pin,family={j:asdict(v)for j,v in models.items()},stages=groups,counts=[{k:int(w)if isinstance(w,np.integer)else w for k,w in rr.items()}for rr in counts],events=[[int(i),int(j)] for i,j in breaks],neighbors=nears,
        hypothesis='按实际承载力延后释放增强，在双票支持的核心趋势盈利时放大，在动能减弱时撤回。若配平后只在少数强趋势赚钱或旧仓未平超限，则反证。MS177C 25%母版，原MS180C 30%与45%对照。加密规则、半导体方向、第三仓选标不变。所有试验预定，允许各组并行计算，四轮逐轮封存。',
        inputs='原63、252共同期倒波动两票一致且母版足额授权时才改。原上游两条调拨前独立指数，按21、63、252共同期对数收益和除以平方和开根号，首期取上一共同日。只看当时已完成的收盘。首次不超过原增速5点，退坡每期10点，实际余量硬约束可优先。信号延迟一日时用上一收盘，义务实时。资格不由成交决定。',
        approach='E在母版25%上加20点乘1减当前1.3倍压力除以85%并截零。旧仓、结转、半导体净义务取严，同向目标与旧仓取大，反向并计，未明确方向的在途另计一次，第三仓按实际义务。存量超过25点的部分也受余量上限。B使15至45整体按余量。M把15以上部分乘clip(1+短势-中势正部,0,1)。F只对新增20点乘双周期较弱势能的正部除以一加该值。组合乘算，A为EFM。S仅用中势替代F并去M，L复用较弱倒波动票离中线距离乘2，不加趋势价格，D用双周期较弱势替代21期衰减，系数clip(1+弱势,0,1)。',
        selection='开发前922期，按两成本分别等风险，只调净日收益标准差较高一侧，匹配0.5%，基础1.075下限0.8至多4次。后487期锁定。每轮诊断代表以原及配平1.3缺口合计最少、匹配合格、较低等风险Calmar、原Calmar、较低配平索提诺依次比较。前三轮最强新增项与精简组比较。若相同安全和匹配条件，双倍率双成本各保留最优训练Calmar 99.5%、年化至多低0.5点、回撤至多深0.1点，优先更少新信号的L、S、D。保留含母版的排名，不按全窗重选。',
        checks='复核入选挑战项，原与配平完整组合需双成本Calmar提升且年化和索提诺不退、日历回撤不增，原年化至少加20点或回撤少5点。对MS168C、同结构25%分列。原强度上限上下2.5点邻档。正常、整体延迟、加密半量、第三仓半量、阻塞、去油、第三仓仅卖慢、仅买慢8项1.3倍无缺口，固定1.5倍标准6项不新增超限天数。14段原倍率逐撤和主压最佳及前三各自切回，另对母版。时序隔21期，扩展或504期滚动每126期在正式、168C、177C、30%、45%与全部新品重选。原736项加10项及2邻档，按双档收益去重PBO六八块、DSR加2项中断，126/252期首尾与63/126期5000抽块，最大段30%、前三60%、胜率60%、PBO20%、DSR95%、邻域70%。前瞻不作门槛。'))
    save(planN,'support',counts);save(planN,'signal',src)
    end(planN,'冻结三轮条件增强和一轮精简。',selected='none')
if __name__=='__main__':initial()
