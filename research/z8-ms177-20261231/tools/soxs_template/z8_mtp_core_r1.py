"""MS173–176. Fixed, causally generated cycle grid. No changes to registered strategies."""
from .z8_mto_audit_r4 import *
from . import z8_mto_audit_r4 as prev,z8_jlv_source as clocksrc,z8_mtp_model_r1 as gen
import inspect
home=R/'z8-ms173-176_20261231';cat=R.parent/'backtest_catalog'/home.name
plan=home/'00-plan';grid=home/'01-grid-r1';lock=home/'02-choices';walk=home/'03-outer';stressdir=home/'04-stress';tests=home/'05-replay';panelP=home/'06-panel';audit=home/'07-audit'
keys=[*gen.members];ctrl=[B,P]
models=['point','platform','ensemble','worst','nested']
beta=(1.075,1.065,1.055)
anchor='429eb19a9964d0f7ae7cd0e49c680368d29a607c6cb5a00cc3a83d49c3b1ea23'
demand=clocksrc.durable.signal
snap=demand.raw/'ledger.json'
versions={k:diag(k)for k in [*keys,'176N1','176N2','176May',*[f'176E{i:02}'for i in range(1,15)]]}
versions[B]=appointed.ID
versions.update({f'{k}-{m}':diag(f'176-{k}-{m}') for k in models for m in ('expand','roll')})
versions.update({k+'-'+str(s):diag(k+'-r'+str(round(1000*s)))for k in keys for s in beta[1:]})
def freeze(p,title,parents,detail):
    p.mkdir(exist_ok=True,parents=True)
    src={f.name:digest(f)for pat in ('z8_mtp_*.py','z8_inverse_support.py','z8_mto_*.py','z8_mtn_*.py','z8_mtm_*.py','z8_ms157t_*.py','z8_mtl_*.py','z8_mtk_*.py','z8_mtj_*.py','z8_msv_ledger_r1.py','z8_jlr_combined.py','z8_msy_math.py','weather_v3_partial_short.py','weather_v3_limit_short.py') for f in Path(__file__).parent.glob(pat)}
    src.update(read(lastReview.verdictdir/'protocol.json')['data_visibility']['code'])
    svsrc={f:digest(build.m.srcdir.parent/f) for f in ['z8-sv43-r-20261229/run43b.py','z8-sv43-r-20261229/state43.py','z8-sv37-20261228/replay37.py','z8-sv31-20261227/replay31.py','z8-sv25-20261227/lean.py','z8-sv13-20261227/model.py']}
    z.freeze(p,dict(strategy_id='Z8.MS'+title,strategy_version='0.1.0',baseline=appointed.ID,controls={B:versions[B],P:versions[P]},variants=versions,capital=S,costs=dict(main=.001,stress=.003),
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


@lru_cache(2)
def ticks(c):
    z0=read(snap)[c]
    i=z0['sessions'].index(z0['dates'][0]);v=np.asarray(z0['marks'])[:,:,0]
    assert i>=253 and z0['dates'][:1301]==list(dates[cut:])
    out={}
    for w in (*gen.short,126,*gen.long):
        def actual(a0):
            vol0=demand.vol(w,a0,i)
            return vol0[:,1]/vol0.sum(1)
        q=actual(v)
        for end0 in (357,609,922,1281):
            part=actual(v[:i+end0-cut+1])
            np.testing.assert_array_equal(q[:len(part)],part)
        out[w]=q
    np.testing.assert_array_equal(np.column_stack([out[w][:1300]for w in (63,126,252)]),votes(c))
    return [{w:float(row[j])for w,row in out.items()}for j in range(1300)]
def branch(c,key,scale=1.075,sc='normal',minute=True,route=None,cap=.25):
    seq=route if route is not None else [key]*1300
    assert len(seq)==1300
    parent=F.cfg('129E');path=[replace(parent,enhancement=(i,x))for i,x in enumerate(seq)]
    signals=ticks(c);trace=np.zeros((1300,3))
    def alloc(pair,r,gross):
        i,choice=pair
        v=signals[i].copy()
        if i:assert r[0]==v[63]and r[2]==v[252]
        else:v.update({63:r[0],252:r[2]})
        value=gen.allocation(choice,v,gross,cap)
        assert min(value)>=0 and sum(value)<=max(cap,.15)+1.e-10
        trace[i]=[1.,*value]
        if choice==B:return splitM_budget('demand',r,gross)
        return value/.15
    splitM_budget=splitM.budget
    inner=officialM(c)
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
    assert min(calls)>=1 and trace[:,0].sum()>0
    assert np.max(x['approval'][:,11:13])<=1.+max(cap,.15)+1.e-9
    x['proposal']=trace
    np.testing.assert_array_equal(x['rights'][1:,:7],x['rights'][:-1,7:14])
    np.testing.assert_allclose(x['payout'][:,2],x['book'][:,2],atol=1.e-7)
    np.testing.assert_allclose(x['fee'].sum(1),x['book'][:,16],atol=1.e-7)
    return x,quotes,mm


def init():
    if check(plan):return
    assert __debug__ and appointed.identity()['parameters']['scale']==1.075 and B==gen.B and P==gen.P
    f=prev.cat/'MS172.binding.json';assert digest(f)==anchor
    inputs=[]
    for sub,h in read(f)['seals'].items():
        d=prev.home/sub;assert prev.check(d) and z.verify(d)==h
        inputs.append(d)
    counts=[];ticks0=[]
    for c in costs:
        q=ticks(c);free=priorN.pathM(c,P)['room'][:,4]<1.e-10
        for i,obs in enumerate(q):ticks0.append(dict(cost=c,day=dates[cut+i],**{'n'+str(w):v for w,v in obs.items()}))
        for name,(u,v)in gen.nodes.items():
            x=np.array([(r[u]-.5)*(r[v]-.5)>0 for r in q])
            for flag in (True,False):
                ix=np.flatnonzero(free&(x==flag))
                counts.append(dict(cost=c,key=name,agree=int(flag),n=len(ix),before=int(sum(ix<982)),after=int(sum(ix>=982)),clusters=int(len(ix)>0)+int(sum(np.diff(ix)>21))))
                assert len(ix)>0
    freeze(plan,'173-176-plan',inputs+[parentDir,staged,refdir,support],dict(source=digest(snap),ref=anchor,registration=digest(appointed.REC),nodes=gen.nodes,blocks=gen.blocks,members=gen.members,scales=beta,
       logic='以MS168C为母版，检验相邻参数区域和不同时间尺度投票能否消除单一周期的时点依赖。最弱段优先检验是否只改善一个阶段。若同风险不增、只在一段有效或引入压力缺口则反证。只调整增强投票。原生持有资格、第三仓实际占用与回收、负债、原半导体档位和交易时钟保持。历史已见，按原时点因果重建。候选无拟合自由特征，固定因果路径在各折仅取当时可见前缀；重做配平、过滤、参数和方法选择。',
       rules='42/63/84与168/210/252个共同期交叉。沿用原倒波动及首次开账日例外。分歧按需求分配15%，严格同向25%，不分币。四个相邻2×2区和全九点均在审批、调速前平均两仓申请，再走一次完整组合。额度不叠加。按5点增长限制和所有风险审批执行。',
       inner='使用前922期开发。每个外层训练窗内尾部连续三块各126期作验证，各自仅用其前21期隔离以前的净收益样本波动配平。冻结基础倍率梯1.075、1.065、1.055，正式不动，误差不超过0.5%优先不调，否则取绝对误差最小，记录不足。打分为该块较低双成本Calmar减正式较低值。单点取平均最高。平台取四点中表现较弱两点平均分最高的区域，部署四点平均，不挑区内赢家。集成为九点均值；最差阶段取四区与全集成中最小块增量最高者，以均值破同分。嵌套主线从四种方法选出的组合中按最弱块、均值、成分多优先。优先最少1.3倍超限日（原及配平）、最少匹配失效，训练后再锁定倍率，不使用外层测试排名。全部方法和失败保留。',
       outer='起始训练756期，隔21期，外层自第777个收益后起，连续四个126期与末128期。扩展及固定756期滚动两种。内外所有折重新生成可选网格、配平并排名。原倍率和配平分别连续成交，跨界保留仓位。时序结果与同条件两基准对比。每折训练日志和前缀防泄漏测试。首109期统一代理不做增量。未复制为独立前瞻。',
       decision='锁定主线与两基准比较，按各自前922期配平后主压分别对正式和母版检验年化及索提诺不降、日历回撤不升、Calmar提高。保留原15%对照。原倍率重大线双档年化加20点或回撤降5点。全窗、前后、后487期、时间外推分列。等名义只归因。冻结胜出后再测增强上限22.5%、27.5%。原14段逐一切回正式、两成本各自撤前三及相对母版最佳和前三；不得删除净值日。高压力原六情景含分钟在途先买，1.3倍不得有缺口，1.5固定本金六项并集不多于正式。累计684项加13个新经济路径及两个邻档按双档净收益去重，PBO六八块、DSR、126/252首尾、集中度、63/126抽块5千次、逐年。计入历史中止两项及倍率试算的DSR另列。PBO不代表整个搜索过程。独立前瞻不设门槛，不自动晋升。'))
    save(plan,'support',counts);save(plan,'votes',ticks0)
    end(plan,'锁定完整参数家族和二层时间窗，不按外层结果重选。',selected='nested')
def path0(c,k,s):
    return grid/f'{c}-{k}-{int(round(s*1000))}.npz'
def bank(c,k,s=1.075):
    if k in ctrl and s==1.075:return priorN.pathM(c,k)
    return load(path0(c,k,s))
def create(c,k,s):
    f=path0(c,k,s)
    x,t,m=branch(c,k,s)
    if k in ctrl and s==1.075:
        v,mm=priorN.normal(c,k);compare_path(x,v)
        for n in mm:np.testing.assert_array_equal(m[n],mm[n])
    _,p=downside(x,m)
    z.store(f,**x,stress13=p)
    print('archived',c,k,s,flush=True)
def build_one(c):
    for k in (P,B,*[t for t in keys if t!=P]):
        for scale in beta[:1] if k==B else beta:create(c,k,scale)
def run():
    init()
    if check(grid):return
    freeze(grid,'173-bank',[plan],dict(revision='沿用冻结参数，修复投票输入的数据类型。',previous=digest(home/'01-grid'/'failed_run.json'),family=keys,scale=beta,controls=ctrl,inputs=digest(snap)))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(build_one,costs))
        end(grid,'固定周期与倍率的因果账本。仅后续折内可见数据用于选择。',selected='nested')
    except Exception as e:failed(grid,e);raise
if __name__=='__main__':run()
