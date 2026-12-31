"""MS144–153. Preregistered ten-round chronological audit, historical only."""
from .z8_mti_fit_r1 import *
from . import z8_mti_run as family,z8_mti_fit_r1 as lastFit,z8_mti_review_r1 as previous,z8_mtj_model as jm
from .z8_mtj_model import RuleJ
home=R/'z8-ms144-153_20261231';cat=home.parent.parent/'backtest_catalog'/home.name
pathsJ=[home/(f'{j:02d}-'+tag)for j,tag in enumerate(['plan','mandate','fit','periods','walk','withdraw','block','local','pressure','placebo','decision'])]
plan,rawdir,fitdir,periods,rolldir,ablation,blocksdir,neardir,testdir,placebo,verdictdir=pathsJ
arms={'144N':RuleJ(),'144X':RuleJ(select_new='extra'),'144R':RuleJ(select_new='recover')}
trials=list(arms);controls=['129E','134C','124E','E','39S','JLR96','140A']
namesJ={k:diag(k) for k in [*trials,*[i+'-risk'for i in trials],'147-expand','147-roll','148-best','148-three','150L','150H','150S','150F','152-flat','152-lag','153-control']}
fixedIDs={k:ALLIDS[k]if k in ALLIDS else diag(k)for k in controls}
def freeze(p,title,parents,detail):
    p.mkdir(exist_ok=True,parents=True)
    src={f.name:digest(f)for f in Path(__file__).parent.glob('z8_mtj_*.py')}
    src.update(read(previous.out/'protocol.json')['data_visibility']['code'])
    z.freeze(p,dict(strategy_id='Z8.MS'+title,strategy_version='0.1.0',baseline=ALLIDS['E'],controls=fixedIDs,variants=namesJ,capital=S,costs=dict(main=.001,stress=.003),
        windows={k:[dates[l],dates[r],r-l]for k,(l,r)in segments.items()},
        parameters=dict(protocol=standard,models={k:asdict(v)for k,v in arms.items()},detail=detail),
        data_visibility=dict(inputs={str(v.relative_to(R)):z.verify(v)for v in parents},code=src,clock='纽约共同日线与 UTC20 原时钟，收盘时的资格、实仓、在途和原始申请可用。分钟只模拟成交及压力。固定MS129E两币上游，HYPE自2025-09-05。'),
        execution='复用母版原引擎与版本，固定75,000 U执行，净收益指数复利。前109期代理，后1300期组合模拟，主压10/30基点，原资金费、SV44-live/plainStep、原第三仓，未退本金与在途义务不提前释放。没有实盘接口。',
        scoring='z8-risk-review@1.1.0。主压成本分别比较，等风险后共同收盘Calmar较低值为主，日历回撤含周末。历史已见，既有失败留档。等名义仅归因，独立前瞻不作为门槛。无自动晋升。'))
def finish(p,**kw):
    z.finish(p,dict(orders=False,production=False,forward=0,**kw))
    out=cat/p.name/'backtest_record.json';out.parent.mkdir(parents=True,exist_ok=True)
    z.write_frozen(out,dict(strategy_id=read(p/'protocol.json')['strategy_id'],artifacts_sha256=dict(protocol=digest(p/'protocol.json'),results=z.verify(p))))
    print('sealed',p.name,flush=True)
def check(p):
    if not(p/'results.json').exists():return False
    meta=read(p/'protocol.json')['data_visibility']
    for f,h in meta['code'].items():assert digest(Path(__file__).with_name(f))==h,f
    for f,h in meta['inputs'].items():assert z.verify(R/f)==h,f
    assert read(cat/p.name/'backtest_record.json')['artifacts_sha256']==dict(protocol=digest(p/'protocol.json'),results=z.verify(p))
    return True
def failed(p,e):
    import traceback
    if not(p/'results.json').exists():z.write_frozen(p/'failed_run.json',dict(protocol_sha256=digest(p/'protocol.json'),error=traceback.format_exc()[-2600:]))





def end(p,review,**extra):
    finish(p,review=review,**extra)
def source(c,k,series='raw'):
    if k in arms:return load(file(rawdir if series=='raw'else fitdir,c,k))
    if k=='140A':return load(file(family.rawdir if series=='raw'else lastFit.fitdir,c,k))
    if k in CAND and series=='risk':return load(hist.fit/f'{c}-{k}-E.npz')
    return full(c,k)
def reference(c,k):
    if k in arms:return load(fitdir/f'{c}-{k}-standard.npz')
    return full(c,'E')
def design():
    record=cat/plan.name/'backtest_record.json'
    if (plan/'results.json').exists() and not record.exists():
        assert digest(family.cat/'MS143.binding.json')=='2d019aaa662170a8558a3bacba09da2d6e7cd1a3cb4af904cb2332c7a425d936'
        assert read(plan/'protocol.json')['strategy_id']=='Z8.MS144-153-plan'
        record.parent.mkdir(parents=True,exist_ok=True)
        z.write_frozen(record,dict(strategy_id='Z8.MS144-153-plan',artifacts_sha256=dict(protocol=digest(plan/'protocol.json'),results=z.verify(plan))))
    if check(plan):return
    official.identity()
    binding=family.cat/'MS143.binding.json'
    assert digest(binding)=='2d019aaa662170a8558a3bacba09da2d6e7cd1a3cb4af904cb2332c7a425d936'
    origin=[]
    for key,h in read(binding)['seals'].items():
        p=family.home/key
        assert family.check(p) and z.verify(p)==h
        origin.append(p)
    assert all(standard in Path(q).read_text(encoding='utf-8')for q in ('AGENTS.md','docs/进化计算引擎.md'))
    freeze(plan,'144-153-plan',origin,dict(previous=digest(binding),purpose='上轮收缩总仓误伤盈利持仓。检验同一压力信号只用于尚未承诺的新增能否留下趋势收益、降低集中度，同时保持尾部防守。原减仓指令和资格不放宽。若提升来自个别行情、选起点、同等风险下失效或发生资金缺口，否决晋升。',
        support='MS129E原申请压力超80%且尚可新增主压各161天，间隔超过21期共16/15组，75%有197/196天，85%有111/111天。超95%仅14/13天，不选突变阈值。沿用80%至95%连续斜坡，升压每期至多收回0.025，回落先退0.0125，连续确认后0.025，满幅相对1.075最多收回0.075。',
        versions='先算完整129E许可。只从其新增正缺口中扣除 min(申请获准名义×折扣,可扣增量)，同向实仓和仍可成交的新增先抵扣。144N 全新增，144X 只限增强，144R 在存量压力下降时让同向尚未满足的上期被扣基础额度免于二次打折。该基础缓解只减本轮附加扣减，不能超过129E批准。只动组合执行，资格与报价类别按原授权。固定模型与对照不变。',
        ranking='144核验库存独立和原账本复现，145同风险校准。只按截至2024-12-31的922期选择供反证的一个机制，主压原及配平后常规1.3压力缺口日合计最少、训练波动容差达标、前三段占比均不超过60%且至少五段正贡献、低Calmar与低索提诺，按顺序比较。同分按N、X、R。若全失败仍按顺序报告，不能以排名代替晋升。与正式MS109b比较，只降低训练期净日波动较高侧基础倍率，0.5%相对误差，1.075至0.8最多四步割线，斜率界0.15到2。后487期不改选。',
        periods='146比较126/252首尾及全起点、全窗和HYPE前后，少于四块证据不足。147扩展与滚动504训练，隔21期每126期在三项、129E、134C、124E中按两成本低Calmar重选，保留库存与上一期义务。148对直接母版按原14段和63期块各成本选最佳与前三段切回并实际重算，另对正式对照年度及事件扣账。149按63、126期配对5000次循环分块重采样，种子149000加长度，HYPE前后及留后单列。事件符号联合翻转，Holm校正。',
        final='150压缩强度0.75/1.25，起始压力75/85两组交叉扰动，至少70%邻居双档Calmar领先。151目标冻结，常规、延迟一期、加密半量、第三仓半量、阻塞与去油，原倍率和配平后1.1/1.3/1.5，1.3无缺口，1.5固定本金超限日不高于原129E。152原倍率同一折扣训练期均值恒定、附加压缩信号延后一期两项反证。153合并635+3+4+2路径，原倍率去重六八块PBO、校正DSR与综合复核，匹配版另列。无独立前瞻及名义否决。保留重大改善线原版年化增加20点或回撤下降5点、配平后段收益和索提诺不降、回撤不深、主压Calmar提升，原有其余稳健性门槛保持。'))
    support=[]
    for c in costs:
        x=source(c,'129E');v=x['approval'];g=x['goal'];h=v[:,31:38]
        new=np.maximum(0.,abs(g)-np.where(g*h>0,abs(h),0.)-np.pad(v[:,38:42],((0,0),(0,3))))
        p=load(file(family.rawdir,c,'129E'))['budget'][:,1]
        for w in [.75,.8,.85,.95]:
            ix=np.flatnonzero((p>w)&(new.sum(1)>1.e-8))
            support.append(dict(cost=c,threshold=w,yes=len(ix),no=len(p)-len(ix),pre=sum(ix<982),post=sum(ix>=982),clusters=int(len(ix)>0)+sum(np.diff(ix)>21)))
    save(plan,'support',support);end(plan,'冻结十轮。全程禁止根据留后结果重选。')

class NewOnly(family.Allocation):
    def snapshot(self,i,total,snap):
        if not i:
            self.step0=0.;self.rising=False;self.before=0.;self.gap=np.zeros(7);self.cuts=[]
        self.pnl=snap[4].copy()
        super().snapshot(i,total,snap)
    def factor(self,gate,i,common,share,raw):
        c=gate.carry5.copy()
        if i:c[4:]=gate.net
        h,p=bm.peak(gate.pos,gate.pending,c,common*share,gate.owed,a.guard.stress)
        self.partial=h,p,1.,1.
        return 1.
    def permission(self,cfg,held,pending,carry,goal,owed,boost,memory,stress,net):
        i,prev,request=memory
        old=self.mass
        approved,beta,info=super().permission(cfg,held,pending,carry,goal,owed,boost,memory,stress,net)
        r=self.rule(i)
        h,p=self.partial[:2]
        if not isinstance(r,RuleJ):
            self.gap[:]=0.;self.before=p;self.step0=0.;self.rising=False
            self.cuts.append(np.r_[p,0.,0.,0.,approved,np.zeros(28),self.pnl])
            return approved,beta,info
        self.step0,self.rising=jm.step(r,self.before if r.stale else p,self.step0,self.rising)
        self.before=p
        proposed,cutq,add,opt,saved=jm.adjust(r,self.step0,old,h,held,pending,approved,goal,boost,self.gap,math0.book_mask(prev,request,goal))
        self.gap=np.maximum(0.,cutq-opt)
        self.cuts.append(np.r_[p,self.step0,h,old,approved,add,opt,cutq,saved,self.pnl])
        if np.max(cutq)>0:
            # The original approval pressure remains a conservative bound.
            beta=np.divide(proposed[4:],goal[4:],out=np.ones(3),where=abs(goal[4:])>1.e-13)
            info[6]+=sum(cutq[:4]);info[7]+=sum(cutq[4:]);info[4]=1.
        return proposed,beta,info
def simulate(c,k,model,scene='normal',scale=None,route=None,minute=False,omit=False):
    obj=[]
    def record(seq):
        m=NewOnly(seq);obj.append(m);return m
    with patch.object(family,'Allocation',record):
        x,t,mm=family.simulate(c,k,model,scene=scene,scale=scale,route=route,minute=minute,omit=omit)
    assert len(obj)==1
    x['permission']=np.stack(obj[0].cuts);w=x['permission']
    assert w.shape==(1300,46) and np.all(w[:,25:32]>=-1.e-11)
    np.testing.assert_allclose(abs(x['goal']),abs(w[:,4:11])-w[:,25:32],atol=1.e-10)
    assert np.max(w[:,25:32]-w[:,11:18])<1.e-10
    np.testing.assert_allclose(x['payout'][:,2],x['book'][:,2],atol=1.e-8)
    np.testing.assert_allclose(x['fee'].sum(1),x['book'][:,16],atol=1.e-7)
    return x,t,mm
def regular(c,k,d=rawdir,sc='normal'):return load(file(d,c,k,sc))
def course(c,k,d=rawdir,sc='normal'):return load(d/f'{c}-{k}-{sc}-minutes.npz')
def raw_work(c):
    for k in ['129E',*trials]:
        v,t,m=simulate(c,k,arms.get(k,base_model('129E')),minute=True)
        if k=='129E':
            compare_path(v,full(c,k));mm=load(F.mfile(c,k,'normal'))
            for field in mm:np.testing.assert_array_equal(m[field],mm[field])
        persist(rawdir,c,k,'normal',v,t,m)
        print(c,k,'ok',flush=True)
def start():
    design()
    if check(rawdir):return
    freeze(rawdir,'144',[plan],dict(binding='首个方案目录绑定继承上一轮路径，被冻结写入器拒绝。修订只绑定本轮目录，旧摘要不变。',name='存量独立、三种新申请与逐值回归',eligibility='延续资格只按前后申请。核实价格漂移、残量、在途均不能新增资格，反向和清仓不覆盖母版。'))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(raw_work,costs))
        rows=[]
        for c in costs:
            for k in trials:
                v=regular(c,k);w=v['permission'];q=w[:,25:32];g=w[:,4:11]
                h=v['approval'][:,31:38];pending=np.pad(v['approval'][:,38:42],((0,0),(0,3)))
                protect=np.minimum(abs(g),np.where(h*g>0,abs(h),0.)+pending)
                assert np.max(protect-abs(v['goal']))<1.e-9
                tr=v['rights']
                for alt0 in [h,h*.01,np.zeros_like(h),-h]:
                    for i in range(len(h)):
                        assert np.array_equal(rights.priority_mask(tr[i,:7],tr[i,7:14],alt0[i],v['approval'][i,17:24],'both'),tr[i,14:21].astype(bool))
                for l,r,ph in [(0,1300,'actual'),(0,982,'pre'),(982,1300,'post')]:
                    ix=slice(l,r);qty=q[ix]
                    rows.append(dict(key=k,cost=c,phase=ph,days=r-l,active=sum(qty.sum(1)>1.e-10),checks=(r-l)*7*4,cut=qty.sum()*S,crypto=qty[:,:4].sum()*S,semi=qty[:,4:].sum()*S,profitable=(protect[ix]*(w[ix,39:46]>0)).sum()*S,recovery=sum(w[ix,32:39].sum(1)>1.e-10),violations=sum((protect[ix]-abs(v['goal'][ix])).max(1)>1.e-9)))
        save(rawdir,'inventory',rows)
        end(rawdir,'原母版净值、审批、目标、成交和分钟完全对齐。候选附加扣减不触及已持与在途覆盖部分。')
    except Exception as e:failed(rawdir,e);raise
if __name__=='__main__':start()
