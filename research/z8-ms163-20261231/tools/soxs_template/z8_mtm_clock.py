"""MS163. Clock isolation and support count. Frozen market replay only."""
from .z8_mtl_run import *
from . import z8_mtl_run as last,z8_ms157t_official as appointed,z8_mtl_stress as stressL
from .z8_mtl_bridge import bridge as oldbridge
import math
home=R/'z8-ms163-166_20261231';cat=R.parent/'backtest_catalog'/home.name
timing=home/'00-timing';planM=home/'01-plan';rounds=[home/q for q in ['02-profit','03-protect','04-slim']]
riskM=home/'05-pressure';testsM=home/'06-tests';auditM=home/'07-audit'
B='157T';ctrl=[B,'157E','129E','E']
trials=['163P','163W','164D','164G','165S','165F']
idsM={k:diag(k) for k in trials+[n+'-risk'for n in trials]+['163dir','163gear','163pair','166L','166H','166walk','166roll','166May','166both','166one','166three','166equal']}
bind='9c688c9a0ec3e4f259cb9b01f09f9ce4bfc7504e14037f0a8b2170fc96de3ed2'
def freeze(p,title,parents,detail):
    p.mkdir(exist_ok=True,parents=True)
    src={f.name:digest(f)for pat in ('z8_mtm_*.py','z8_ms157t_*.py','z8_mtl_*.py','z8_mtk_*.py','z8_mtj_*.py','z8_msv_ledger_r1.py','z8_jlr_combined.py','z8_msy_math.py','weather_v3_partial_short.py','weather_v3_limit_short.py') for f in Path(__file__).parent.glob(pat)}
    src.update(read(lastReview.verdictdir/'protocol.json')['data_visibility']['code'])
    svsrc={f:digest(build.m.srcdir.parent/f) for f in ['z8-sv43-r-20261229/run43b.py','z8-sv43-r-20261229/state43.py','z8-sv37-20261228/replay37.py','z8-sv31-20261227/replay31.py','z8-sv25-20261227/lean.py','z8-sv13-20261227/model.py']}
    z.freeze(p,dict(strategy_id='Z8.MS'+title,strategy_version='0.1.0',baseline=appointed.ID,controls=refs4,variants=idsM,capital=S,costs=dict(main=.001,stress=.003),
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
def clock_pass(c,tag,mode='normal',adjust=None,folder=None):
    # Isolate SMH direction and the outer permission while keeping both short books on time.
    r=build.innerlib()
    orig=r.direction;current=r.sv.setgear
    def shifted(*args):
        targets=orig(*args)
        if mode not in ('dir','pair'):return targets
        original=r.paths[r.ds[0]][0]
        days=list(original)
        assert days==sorted(days)
        return {d:(targets[days[i-1]] if d>r.ds[0]else original[days[i-1]] if d==r.ds[0]else original[d])for i,d in enumerate(days)}
    notes=[]
    def levels(*args):
        view='delay' if mode in ('gear','pair') else args[-1]
        raw=current(*args[:-1],view)
        market=args[1]
        prev=1.;prices=[];history=[];prevused=1.
        for i,d in enumerate(r.ds):
            mark=float(market[d]['nav'])
            assert mark>0
            prices.append(math.log(mark))
            base=raw[d];official=appointed.gear(base,prev)
            idx=i-int(view=='delay')
            move=lambda n:prices[idx]-prices[max(0,idx-n)]if idx>0 else 0.
            obs=dict(day=d,i=i,base=base,prior=prev,normal=official,mark=mark,d1=move(1),d3=move(3),d5=move(5),d10=move(10),d20=move(20))
            new=official if adjust is None else adjust(obs,history,prevused)
            assert .5<=new<=base+1.e-12
            raw[d]=new
            notes.append(dict(**obs,used=new,changed=int(abs(new-official)>1.e-10)))
            history.append(obs);prev=base;prevused=new
        return raw
    case=mode if mode in ['delay','partial']else 'normal'
    with patch.object(r,'direction',shifted),patch.object(r.sv,'setgear',levels):
        u,orders,_,fills=build.inside(c,[Rule()]*1300,case)
    assert len(notes)==1301
    if folder:
        save(folder,c+'-'+tag+'-stages',notes)
        save(folder,c+'-'+tag+'-fills',fills)
    return u,notes
def timing_worker(c):
    rows=[]
    for mode in ['normal','dir','gear','pair','delay']:
        u,notes=clock_pass(c,mode,mode,folder=timing)
        if mode=='normal':
            prev=sleeve(staged,c,B)
            for f in prev:np.testing.assert_array_equal(prev[f],u[f],err_msg=f)
            x=basic(c)[0]
        else:
            x,t,m=execute_book(c,'163'+mode,single,u,minute=True)
            if mode=='delay':compare_path(x,basic(c,B,'innerLag')[0])
            persist(timing,c,mode,'raw',x,t,m)
        for phase,(i,j) in segments.items():
            for ref in [B,'129E']:
                y=basic(c,ref,'innerLag'if mode=='delay'else'normal')[0]
                rows.append(dict(cost=c,case=mode,ref=ref,phase=phase,**metric(x,y,i,j)))
    save(timing,'results-'+c,rows)
def run():
    assert __debug__ and appointed.identity()['parameters']['scale']==1.075
    f=last.cat/'MS162.binding.json'
    assert digest(f)==bind
    parents=[]
    for name,h in read(f)['seals'].items():
        p=last.home/name
        assert last.check(p) and z.verify(p)==h
        parents.append(p)
    if check(timing):return
    freeze(timing,'163-clock',parents+[staged],dict(registration=digest(appointed.REC),anchor=bind,decision='先锁定正式 MS157T 原倍率。正常、仅 SMH 方向晚一期、仅外层许可晚一期、二者晚一期，短仓时钟固定。原内部延迟另列，核实短仓伴随影响。只做归因，不作为经济试验。提取半导体未增强组合的当日净值作信号覆盖检查。'))
    try:
        with ProcessPoolExecutor(2)as pool:list(pool.map(timing_worker,costs))
        end(timing,'复核原档与原内部延迟，另拆方向、增强及联合，保留全部成本。',selected=B)
    except Exception as e:failed(timing,e);raise
if __name__=='__main__':run()
