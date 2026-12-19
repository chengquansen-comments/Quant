"""Z3.84–86 execution-only research. No private endpoints, no live orders."""
from . import z3_passive83 as old,z3_retry85_support as support,z3_passive83_check as oldchk
from .z3_passive83 import (OFFICIAL,LABEL,SIZE,ROOT,R,COST,CONTEXTS,engine,base,read_json,jm,
    z,x,g,f,setup,verify,price,bucket,BUCKETS,gate,HYPE,np,Path,inspect,FunctionType,SimpleNamespace,
    json,digest,atomic_write,canonical,catalog_lock,ProcessPoolExecutor,as_completed)
from .z3_factorial77 import p,d
OUT=ROOT/'z3-retry-85_20261220'
TMP=OUT/'paths'
CUT=old.key('cut',50)
ALL=old.key('all',50)
CONTROLS=[LABEL,CUT,ALL]
RULES=['84-risk','85-retry','85-two','85-open','85-cut','85-all','86-gap']
def key(r,u=50):return f'Z3.{r}-{u}@0.1.0'
CASES={key(r,u):(r,u) for r in RULES for u in (25,50,75)}
CENTERS=[key(r) for r in RULES]
MAIN=key('85-retry')
NAMES=CONTROLS+CENTERS
def freeze():
    prior=read_json(old.OUT/'protocol.json')
    check=read_json(oldchk.SENS/'results.json')
    assert digest(Path(old.__file__))==prior['data_visibility']['script']
    assert digest(R/'requests.json')==prior['data_visibility']['reference']
    scenarios=dict(fixed='7.5万固定，保留库存，每次共同收盘后现金重置',compound='7.5万起始连续复利',
      small='5万固定',large='10万固定',delay='推迟一轮日线',slow='各阶段前5分钟不成交')
    rules={'84-risk':'仅减仓，目标权重未降为0，下降但非清仓为半个参数，清仓为整个参数。',
       '85-retry':'仅同币上轮到期仍有余量且本轮还需减仓，首轮不动，累计1/2/3次失败分别半个、一个、一个半参数，封顶100%。',
       '85-two':'同retry但等两轮到期失败后才开始第一步。',
       '85-open':'在retry上，当前首挂未完成时，纽约开盘仅对余量提前加一步。',
       '85-cut':'在减仓靠近50%上，每次到期失败后追加半个参数。',
       '85-all':'在双向靠近50%上，只有减仓到期失败才追加半个参数。',
       '86-gap':'仅减仓。各阶段开盘价低于信号锚时，把信号锚按参数比例向该阶段开盘价移动，重算原偏离并保留被动一跳。'}
    return dict(strategy_id='z3-retry-85',strategy_version='0.1.0',baseline=OFFICIAL,capital=CONTEXTS,windows=prior['windows'],costs=x.Z1.FEES,
        controls=CONTROLS,variants=CASES,scenarios=scenarios,
        parameters=dict(rules=rules,centers=CENTERS,neighbors=[25,75],primary=MAIN,events=prior['parameters']['events'],
          support=support.check(),standard=gate.ID,common={k:check['results'][k]['main']['top3']['skipped'] for k in (CUT,ALL)}),
        execution='沿用Z3.81固定规模账本、日线目标与风险门控。纽约共同收盘后北京时间08首挂，纽约开盘仅重报价到期前余量，下一08失效，不追溯重判。仅在上一请求实际到期后计算连续失败，至少一手未成且下一共同决策仍需卖；足额、断档、无卖或转买重置。只对本轮授权数量改价，不叠加旧单。靠近比例针对原限价到各阶段开盘成交代理外侧一跳的距离，向被动侧取整。分钟只模拟成交。无真实委托。',
        scoring='全路径重放，双成本较低共同Calmar，中心50，邻档25/75不替换。对照原、减仓50、双向50。要求双成本减仓名义覆盖提高、指数年化及现金净盈亏不降、逐日回撤减小。按13段中双成本平均相对净对数贡献排序，撤销本方案前三正段及共同双向和减仓50前三段，段内恢复原挂法，库存和失败计数连续。另对每个对照按增量贡献撤销最佳段和前三段，段内回对照。预热126后双端126/252，504扩展训练每126重选隔一轮。等名义、晚一决策、慢成交、不同执行规模、复利、前后篮子、6/8块PBO和DSR，独立前瞻未完成。没有自动晋升。',
        data_visibility=dict(reference=verify(),script=digest(Path(__file__)),support=digest(Path(support.__file__)),old=digest(Path(old.__file__)),
          evidence={folder.name:z.pool.shared.old.verified(folder) for folder in (old.OUT,oldchk.SENS,R)}))
def decision(k,cut,age,first,flat,lower):
    if k==LABEL:return 0.
    if k==CUT:return 50. if cut else 0.
    if k==ALL:return 50.
    spec,u=CASES[k]
    if not cut:return 50. if spec=='85-all' else 0.
    if spec=='84-risk':return u if flat else u/2 if lower else 0.
    if spec=='86-gap':return -u
    step=age
    if spec=='85-two':step=max(age-1,0)
    if spec=='85-open' and not first:step+=1
    floor=50 if spec in ('85-cut','85-all') else 0
    return min(100.,floor+min(3,step)*u/2)
def quote(k,j,cut,age,first,flat,lower,anchor,opening,buy,depth,tick):
    rate=decision(k,cut,age,first,flat,lower)
    if rate<0:
        center=anchor+min(0.,opening-anchor)*(-rate/100)
        val=engine.long_price(center,opening,buy,depth,tick)
    else:
        val=old.quote(('all',rate) if rate else None,j,cut,first,anchor,opening,buy,depth,tick)
    assert val>0 and (val<opening if buy else val>opening)
    return val

def compiler(slow=False):
    original=inspect.getsource(engine.replay)
    def patch(a,b):
        nonlocal original
        assert original.count(a)==1,a
        original=original.replace(a,b)
    patch('    last=0','    last=0\n    expired={}; extra=[]')
    patch('                buy=r>0','''                buy=r>0
                prev_i,deadline,streak=expired.get(j,(-2,0,0))
                assert deadline<=submit
                age=streak if reduce[j] and prev_i+1==i else 0
                lower=common[j]<weights[max(0,i-lag),j]-1e-12
                if age:assert reduce[j] and not buy''')
    patch('limit=long_price(anchor[j],a[begin,j,0],buy,dep,tick[j])',
          'limit=quote(rules[i],j,bool(reduce[j]),age,begin==submit,flat[j],lower,anchor[j],a[begin,j,0],buy,dep,tick[j])')
    patch('                orders.append([day,kind,','''                # Only the next scheduled submission may read the final status.
                failed=bool(reduce[j] and abs(r)-filled>=.5*lot[j])
                expired[j]=(i,stop,age+1 if failed else 0)
                if reduce[j]:
                    extra.append([i,j,age,bool(flat[j]),bool(lower),float(-r),float(filled),float(anchor[j]),failed,quotes])
                orders.append([day,kind,''')
    if slow:
        patch('a[begin+1:end-1,j]','a[begin+6:end-1,j]')
        patch('begin+2+int(h)','begin+7+int(h)')
    patch('    return stats,result','    if full:result["cuts"]=extra\n    return stats,result')
    env=dict(vars(base),inspect=SimpleNamespace(getsource=lambda f:original))
    fn=FunctionType(base.compile_engine.__code__,env)()
    return FunctionType(fn.__code__,dict(fn.__globals__,quote=quote),argdefs=fn.__defaults__)

def init():
    global dates,plans,data,sim,slower
    dates,plans,data=setup()
    sim=compiler()
    slower=compiler(True)
def stats_cuts(cuts):
    def group(rows):
        nominal=sum(u[5]*u[7] for u in rows)
        left=sum((u[5]-u[6])*u[7] for u in rows)
        return dict(requests=len(rows),missed=sum(u[8] for u in rows),requested=nominal,left=left,coverage=1-left/nominal if nominal else None)
    masks={'all':cuts,'first':[u for u in cuts if not u[2]],'retry':[u for u in cuts if u[2]],'twice':[u for u in cuts if u[2]>=2],'flat':[u for u in cuts if u[3]],'tail':[u for u in cuts if dates[u[0]]>=HYPE]}
    for j,s in enumerate(('BTC','ETH','SOL','HYPE')):masks[s]=[u for u in cuts if u[1]==j and u[2]]
    return {n:group(rows) for n,rows in masks.items()}
def path(item):
    return TMP/('-'.join(item[:3])+'.json')
def task(item):
    k,c,tag,*opt=item
    schedule=[k]*len(dates)
    if opt:
        for i,j,other in opt[0]:schedule[i:j]=[other]*(j-i)
    fn=slower if tag=='slow' else sim
    fn.__globals__['rules']=schedule
    size,fixed=CONTEXTS.get(tag,(SIZE,True))
    detail=tag=='fixed'
    a,b=fn(data,dates,*plans[c],x.Z1.FEES[c],OFFICIAL,tag='delay' if tag=='delay' else 'normal',seed=size,fixed=fixed,full=detail)
    if detail:
        a['retries']=stats_cuts(b['cuts'])
        assert abs(a['retries']['all']['coverage']-a['exit']['coverage'])<1e-10
        a['counts']=old.totals(b['orders'])
        if k==LABEL:
            prior=read_json(OUT/'protocol.json')['parameters']['support'][c]
            assert prior['retry']['n']==a['retries']['retry']['requests'] and prior['retry']['miss']==a['retries']['retry']['missed']
    if k in CONTROLS and not opt:
        src=oldchk.SENS if tag=='slow' else old.OUT
        if tag=='slow':ref=read_json(src/'results.json')['results'][k][c]['skip5']['stats']
        else:ref=read_json(old.file((c,k,tag)))['stats'] if old.file((c,k,tag)).exists() else read_json(src/'results.json')['results'][k][c][tag]
        for field in ('pnl','calmar','calendar_dd','ending'):np.testing.assert_allclose(a[field],ref[field],rtol=1e-10)
    val=dict(stats=a)
    if detail:val.update(path={v:b[v] for v in ('nav','gross','calendar')},cuts=b['cuts'])
    if tag=='walk':val.update(nav=b['nav'])
    return item,val
def execute(items):
    todo=[i for i in items if not path(i).exists()]
    print('replays',len(todo),flush=True)
    with ProcessPoolExecutor(max_workers=6,initializer=init) as pool:
        for j,job in enumerate(as_completed([pool.submit(task,i) for i in todo]),1):
            i,val=job.result()
            atomic_write(path(i),canonical(val))
            if not j%20 or j==len(todo):print(j,flush=True)
def run():
    TMP.mkdir(parents=True,exist_ok=True)
    with catalog_lock(OUT):
        proto=freeze()
        lock=OUT/'protocol.json'
        if not lock.exists():jm.write_frozen(lock,proto)
        else:assert read_json(lock)==json.loads(json.dumps(proto))
        execute([(k,c,tag) for tag in [*CONTEXTS,'slow'] for c in COST for k in ([*CONTROLS,*CASES] if tag=='fixed' else NAMES)])
if __name__=='__main__':run()
