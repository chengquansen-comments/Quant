"""MS139. Locked risk standard. No production changes, order access or new trading rule."""
from .z8_mtg_review_r1 import *
from . import z8_mtg_run_r1 as prior,z8_mtg_review_r1 as report138
from .z8_mtg_cost import probe
from .z8_mtg_gross import diagnostic
from . import z2_robustness as rb

home=R/'z8-ms139_20261231'
cat=R.parent/'backtest_catalog'/home.name
plan=home/'00-plan';fit=home/'01-matched';deep=home/'02-pressure'
stages=['normal','single','half','half3','stuck','omit']
basekeys=['E','39S','JLR96']
standard='z8-risk-review@1.0.0'
protocol_note="自北京时间 2026-12-31 起，Z8 三仓晋升按 `z8-risk-review@1.0.0` 复核。以事前冻结的等风险对照和双成本共同收盘 Calmar 为主，主、压成本分别比较，排名取两档较低值。等名义敞口只作归因，保留测算与残差，不作为晋升否决项。保留其他稳健性验收、极端资金缺口和独立前瞻要求。既往报告不改写。\n\n等风险匹配默认用训练期共同收盘组合净收益的样本标准差，按原成本独立计算。事前冻结训练期、锁定验证期、标尺、调节侧与误差容限。只用训练期风险决定调节倍率，按原时钟、库存、资金和成交重新走完整组合，分别披露校准误差和后续风险漂移。两档都须优于预设基准的 Calmar。不能用全窗结果反推执行杠杆。名义匹配失败或收益落后不参与否决。等风险不免除生存、回撤、执行和样本稳健性要求，仍按 Z2 标准复核其余项目，禁止自动晋升。"
versions={f'139-{k}-{b}':diag(f'139-{k}-{b}')for k in CAND for b in basekeys}
def seal(p,tag,parents,goal):
    p.mkdir(exist_ok=True,parents=True)
    src={q.name:digest(q)for q in Path(__file__).parent.glob('z8_mth_*.py')}
    src.update(read(report138.summary/'protocol.json')['data_visibility']['code'])
    z.freeze(p,dict(strategy_id='Z8.MS139-'+tag,strategy_version='0.1.0',baseline=ALLIDS['E'],controls=ALLIDS,variants=versions,
        capital=S,costs=dict(main=.001,stress=.003),windows={k:[dates[l],dates[r],r-l]for k,(l,r)in segments.items()},
        parameters=dict(standard=standard,scope=goal,candidates=CAND,secondary=basekeys[1:],original=1.075,train=train,relativeVolTolerance=.005,iterations=4,scale=[.8,1.075],slope=[.15,2.],scenes=stages,signals={k:asdict(F.cfg(k))for k in CAND}),
        data_visibility=dict(code=src,inputs={str(t.relative_to(R)):z.verify(t)for t in parents},clock='沿用纽约共同收盘与加密UTC20，日线决策，已完成分钟仅用于成交和压力核验。截止2026-12-10。首109期代理，后1300期执行。预热与状态按各版本连续继承。'),
        execution='固定75000 U 的完整三仓净收益指数连乘。SV44-live 和 plainStep。两币参考、订单、结转义务、资本与资金费全部保留。正式 MS109b 原油映射保留。未核实不放行，历史模拟，无实盘委托。',
        scoring='以正式MS109b为主，同训练波动后的留后段双档分别比较共同收盘Calmar，按较低值排序。等名义数据只归因，不进入判断与排序。沿用非名义门槛。未见前瞻为零。'))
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




def prepare():
    if check(plan):return
    official.identity()
    f=prior.cat/'MS138.binding.json'
    assert digest(f)=='8117823e625b8b56bf9b5113f78ce884c8c02a75ed0079ce21906512fb5b9717'
    sources=[]
    for name,h in read(f)['seals'].items():
        q=prior.home/name
        assert prior.check(q) and z.verify(q)==h
        sources.append(q)
    for src in ['AGENTS.md','docs/进化计算引擎.md']:
        assert standard in Path(src).read_text(encoding='utf-8')
    assert train==922 and N==1409 and dates[train]=='2024-12-31'
    seal(plan,'protocol',sources,dict(note=protocol_note,source=digest(f),
        intention='按用户新口径重新评价三项。强基线正式 MS109b，另对39S和JLR96配平。风险采用训练期共同日净收益样本标准差乘根号252，每成本独立。仅降低风险较高一侧双核基础倍率。按 MS138 方法比例起步、割线更新，误差最小者入选，绝不按验证收益选择倍率。锁定至结束，不根据验证段波动回调。未达容差标不足。MS129E须与上轮重合配平逐值一致。已见历史不当独立前瞻。',
        ranking='第一层为是否达到完整稳健性及生存要求。业绩主检验以487期留后段两档各自Calmar严格较高、净年化及索提诺不降、日历回撤不深。低Calmar为主排名。全窗、实际执行段、HYPE前后及BZ可用段同尺度报告。原同本金全窗及重大改善门槛保留。统一压力线1.3倍无缺口，1.5倍保留原对照。额外以配平倍率重演六种情景，单移、半量、阻塞、去油的表现和压力单列。原始策略失败不以配平后结果覆盖。',
        tests='沿用z2-robustness@1.0.0其余条件。每成本首尾每126/252期Calmar胜率均至少60%且至少4段。累计族PBO上限20%，DSR校正95%。原14段集中度最大不超过30%、前三不超过60%、至少五正段，比较撤最佳和邻档70%。校验历史滞后、顺序外推及独立前瞻，缺证不算通过。历史撤回未针对正式版本完整切回的只作分解。原守门失败留档，不在新结论里混入等名义否决。不得自动晋升。'))
    save(plan,'trials',[dict(key=k,baseline=b,version=versions[f'139-{k}-{b}'],mode='primary'if b=='E'else'context')for k in CAND for b in basekeys])
    finish(plan,qualified=False)
def model(c,k,s,sc='normal',minute=False):
    mod=F if k=='134C'else parentRun
    return mod.simulate(c,k,mod.cfg(k),scene='normal' if sc=='omit' else sc,scale=s,minute=minute,omit=sc=='omit')
def vol(x,l=0,r=train):
    return float(np.std(returns(x)[l:r],ddof=1)*np.sqrt(252))
def calibrated(c,k,b,cache):
    x,y=full(c,k),full(c,b)
    assert vol(x)>=vol(y),(c,k,b)  # the six frozen training histories
    s=1.075
    diff=vol(x)/vol(y)-1
    trials=[[s,diff]];best=abs(diff),s,x
    for i in range(4):
        if best[0]<=.005:break
        deriv=(1.+diff)/s
        if i:
            p0,d0=trials[-2]
            if abs(s-p0)>1.e-9:deriv=np.clip((diff-d0)/(s-p0),.15,2.)
        s=float(np.clip(s-diff/deriv,.8,1.075))
        if any(abs(s-v[0])<1.e-9 for v in trials):break
        if (k,s) not in cache:cache[k,s]=model(c,k,s)[0]
        trial=cache[k,s]
        diff=vol(trial)/vol(y)-1
        trials.append([s,diff])
        if abs(diff)<best[0]:best=abs(diff),s,trial
    err,scale,v=best
    if k=='129E' and b in ['E','39S']:
        known=pick(table(prior.three,'match-'+c),ref=b,phase='full')[0]
        orig=load(prior.three/(c+'-train-'+b+'.npz'))
        assert abs(scale-float(known['scale']))<1.e-10
        np.testing.assert_allclose(v['nav'],orig['nav'],rtol=1.e-9,atol=1.e-10)
    for q in (v,y):
        np.testing.assert_allclose(q['nav'][1:]/q['nav'][:-1]-1,q['rows'][:,:3].sum(1),atol=1.e-10)
        np.testing.assert_allclose(q['cal'][days],q['nav'],rtol=1.e-10)
    storepath(fit,f'{c}-{k}-{b}',v)
    print('locked',c,k,b,scale,err,flush=True)
    out=[]
    for ph,(l,r)in segments.items():
        mv=metric(v,y,l,r);my=metric(y,y,l,r)
        out.append(dict(cost=c,key=k,ref=b,phase=ph,scale=scale,error=err,matched=int(err<=.005),trials=trials,start=dates[l],end=dates[r],
            vol=vol(v,l,r),refVol=vol(y,l,r),refGross=my['gross'],otherCM=my['calmar'],otherDD=my['dd'],otherCAGR=my['cagr'],otherSortino=my['sortino'],**mv))
    return out
def worker(c):
    rows=[]
    for k in CAND:
        for b in basekeys:rows+=calibrated(c,k,b,{})
    save(fit,'results-'+c,rows)
def scenario(c):
    tab=defaultdict(list)
    for k in CAND:
        s=float(pick(table(fit,'results-'+c),key=k,ref='E',phase='full')[0]['scale'])
        for sc in stages:
            x,logs,mm=model(c,k,s,sc,True)
            parentRun.persist(deep,c,k,sc,x,logs,mm)
            if sc=='normal':
                original=load(fit/f'{c}-{k}-E.npz')
                for name in original:np.testing.assert_array_equal(original[name],x[name])
            assert sum(mm['minutes'])==2723100 and max(mm['submit_error'])<1.e-5 and max(mm['close_error'])<1.e-5
            y=F.stresspath(c,'E',sc)
            for ph in ('full','pre','post','late','actual'):
                l,r=segments[ph]
                a0,b0=metric(x,y,l,r),metric(y,y,l,r)
                tab['performance'].append(dict(cost=c,key=k,case=sc,phase=ph,scale=s,refVol=vol(y,l,r),vol=vol(x,l,r),otherDD=b0['dd'],otherCM=b0['calmar'],**a0))
            day={key:val for key,val in pair.sheet(dict(x,nav=x['nav'][cut:]),1.3).items() if key!='upper'}
            six=pair.sheet(dict(x,nav=x['nav'][cut:]),1.5)['fixed']
            minute={'minute_'+key:mm['peak_'+key]for key in ['equity','pending','tie_first','buy_first']}
            pressure=day|minute
            biggest=np.maximum.reduce(list(pressure.values()))
            for stage,v in pressure.items():
                tab['stage'].append(dict(cost=c,key=k,case=sc,stage=stage,peak=max(v),hits=sum(v>=1.),day=dates[cut+int(v.argmax())]))
            for ph in ('full','pre','post','late'):
                l,r=segments[ph];j=max(l-cut,0)
                v=biggest[j:r-cut];idx=int(v.argmax())+j
                tab['risk'].append(dict(cost=c,key=k,case=sc,phase=ph,peak=max(v),day=dates[cut+idx],stage=max(pressure,key=lambda f:pressure[f][idx]),hits=sum(v>=1.),above99=sum(v>=.99),hitList=' '.join(dates[cut+j+q]for q in np.flatnonzero(v>=1.))))
            tab['daily'].extend(dict(key=k,cost=c,case=sc,day=dates[cut+i],peak=t,heavy=six[i])for i,t in enumerate(biggest))
            b=x['book'];o=x['order']
            tab['execution'].append(dict(cost=c,key=k,case=sc,filled=o[:,:,1].sum()/o[:,:,0].sum(),exitRate=o[:,1:,1].sum()/o[:,1:,0].sum(),fees=b[:,[14,16,17]].sum(),fund=b[:,15].sum(),transfer=b[:,16].sum(),outstanding=x['inv'][:,4].mean(),cryptoDays=sum(o[:,:,1].sum(1)>1.e-10)))
        for name,rows in tab.items():
            if len(rows) and k==CAND[-1]:save(deep,name+'-'+c,rows)
def run():
    prepare()
    with ProcessPoolExecutor(2)as pool:
        for p,name,task,parents in [(fit,'risk',worker,[plan]),(deep,'stress',scenario,[plan,fit])]:
            if check(p):continue
            seal(p,name,parents,dict(reason='重演各版本校准组合，固定迭代器，仅使用训练期风险。压力场景沿用对正式版本的匹配倍率，余下指标不反向影响审批。'))
            try:
                list(pool.map(task,costs))
                finish(p,qualified=False)
            except Exception as err:failed(p,err);raise
if __name__=='__main__':run()
