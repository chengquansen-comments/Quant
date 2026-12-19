"""Z3.87–89 close-based reduction attribution and repricing tests."""
from .z3_causes87_inputs import *
from . import z3_causes87_inputs as inp
from .z3_unfilled82 import SOURCE
OUT=ROOT/'z3-causes-87-results_20261220'
TMP=OUT/'runs'
A=r85.key('84-risk')
B=r85.key('86-gap')
CONTROLS=[LABEL,A,B]
RULES=['87-'+label for label in (*CATS,'allflat','oneflat','drift','othercut')]+['88-gap','89-either','89-both']
def key(r,u=50):return f'Z3.{r}-{u}@0.1.0'
CASES={key(r,u):(r,u) for r in RULES for u in (25,50,75)}
CENTERS=[key(r) for r in RULES]
MAIN=CENTERS[0]
NAMES=CONTROLS+CENTERS
def maskkey(m):
    if not m:return LABEL
    if m==15:return CUT
    if m in (1,2,4,8):return CENTERS[m.bit_length()-1]
    return f'Z3.87-set-{m:04b}@0.1.0'
for m in range(1,15):
    if m not in (1,2,4,8):CASES[maskkey(m)]=('set',m)
for label in CATS[1:]:CASES[key('87-share-'+label)]=('share',CATS.index(label))
PARTIAL=key('87-nonflat',25)
CASES[PARTIAL]=('partial',25)
def freeze():
    prior=read_json(r85.OUT/'protocol.json')
    assert digest(Path(r85.__file__))==prior['data_visibility']['script']
    summary=read_json(ROOT87/'factors.json')
    counts={c:t['support'] for c,t in summary.items()}
    joint=read_json(r85.OUT/'results.json')
    spans=prior['parameters']['events']
    common={k:[spans[i] for i in joint['audits'][k][LABEL]['top']] for k in [A,B]}
    return dict(strategy_id='z3-causes-87',strategy_version='0.1.0',baseline=OFFICIAL,execution_reference=LABEL,capital=CONTEXTS,windows=prior['windows'],costs=x.Z1.FEES,
        controls=CONTROLS,variants=CASES,scenarios=prior['scenarios'],
        parameters=dict(centers=CENTERS,neighbors=[25,75],primary=MAIN,events=spans,support=counts,standard=gate.ID,common=common,
        masks={str(i):maskkey(i) for i in range(16)},mask_bits=CATS,
        rules='87仅改指定原因减仓价：目标归零优先，剩余未下调归普通，非零目标降低按对数降幅最大分为其他、预算、趋势。其他含底层与资金比例、保证金门控。普通及清仓各拆两项；混合降幅另以正贡献比例缩放报价。16个组合开关做Shapley，满配复现仅减仓50。88按应减数量除以实持数量线性调靠近幅度。89取同强度84、86中更靠近市场或更保守的卖价，不叠加。'),
        execution='复用正式日级信号、分步预算、目标与保证金保护。固定7.5万，纽约共同收盘现金重置，保留库存。北京08首挂，纽约开盘仅改有效余量，次日08失效。报价按当阶段开盘价外一跳作被动代理，分钟仅模拟成交，主压参与1%/0.5%，V7冻结日收益。中心50%，邻档25/75，不增加交易点。',
        scoring='按双成本较低Calmar选择，预热126双端126/252，504扩展126步隔一轮滚动，分篮子、双成本、等平均名义、晚一日、排除前5分钟、5万和10万、复利。6/8块PBO、DSR、收益与集中度。对原版、84、86要求双成本现金和年化不降、自然日回撤下降且覆盖提高。按13段双成本平均对数超额选前三正贡献段，段内切回对应对照，保留库存全程重放；另按84、86共同段切回原规则，单档成本排序和现金排序复核。所有配置和反例保留。不自动晋升。',
        data_visibility=dict(reference=verify(),script=digest(Path(__file__)),input_code=digest(Path(inp.__file__)),factors=digest(ROOT87/'factors.json'),price=digest(Path(old.__file__)),previous=z.pool.shared.old.verified(r85.OUT)))
def quote(k,j,cut,age,first,flat,lower,anchor,opening,buy,depth,tick,i,ratio,allflat,factors):
    args=(j,cut,age,first,flat,lower,anchor,opening,buy,depth,tick)
    if not cut:return r85.quote(LABEL,*args)
    if k in CONTROLS or k==CUT:return r85.quote(k,*args)
    spec,u=CASES[k]
    cat,logs,mix=factors[i][j]
    assert flat==(cat==0)
    if spec.startswith('89-'):
        vals=[r85.quote(r85.key(r,u),*args) for r in ('84-risk','86-gap')]
        return min(vals) if spec=='89-either' else max(vals)
    if spec=='88-gap':amount=u*min(1.,ratio)
    elif spec=='set':amount=50 if u&(1<<cat) else 0
    elif spec=='share':
        den=sum(max(0.,v) for v in logs)
        amount=50*max(0.,logs[u-1])/den if den>0 else (50 if u==cat else 0)
    elif spec=='partial':amount=u if lower and not flat else 0
    else:
        label=spec[3:]
        apply=(label==CATS[cat] or flat and label==('allflat' if allflat else 'oneflat')
            or cat==1 and label==('othercut' if lower else 'drift'))
        amount=u if apply else 0
    return old.quote(('cut',amount) if amount else None,j,cut,first,anchor,opening,buy,depth,tick)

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
          'limit=quote(rules[i],j,bool(reduce[j]),age,begin==submit,flat[j],lower,anchor[j],a[begin,j,0],buy,dep,tick[j],max(0,i-lag+1),abs(r)/max(abs(qty[j]),lot[j]),not np.any(common[:4]),factors)')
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
    global dates,plans,data,sim,slower,details
    details=read_json(ROOT87/'factors.json')
    dates,plans,data=setup()
    sim=compiler()
    slower=compiler(True)
def stats_cuts(cuts,c):
    def group(rows):
        nominal=sum(u[5]*u[7] for u in rows)
        left=sum((u[5]-u[6])*u[7] for u in rows)
        return dict(requests=len(rows),missed=sum(u[8] for u in rows),requested=nominal,left=left,coverage=1-left/nominal if nominal else None)
    masks={'all':cuts,'first':[u for u in cuts if not u[2]],'retry':[u for u in cuts if u[2]],'twice':[u for u in cuts if u[2]>=2],'flat':[u for u in cuts if u[3]],'tail':[u for u in cuts if dates[u[0]]>=HYPE]}
    for j,s in enumerate(('BTC','ETH','SOL','HYPE')):masks[s]=[u for u in cuts if u[1]==j and u[2]]
    for j,tag in enumerate(CATS):masks[tag]=[u for u in cuts if details[c]['causes'][u[0]][u[1]][0]==j]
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
    fn.__globals__['factors']=details[c]['causes']
    size,fixed=CONTEXTS.get(tag,(SIZE,True))
    detail=tag=='fixed'
    a,b=fn(data,dates,*plans[c],x.Z1.FEES[c],OFFICIAL,tag='delay' if tag=='delay' else 'normal',seed=size,fixed=fixed,full=detail)
    if detail:
        a['retries']=stats_cuts(b['cuts'],c)
        assert abs(a['retries']['all']['coverage']-a['exit']['coverage'])<1e-10
        a['counts']=old.totals(b['orders'])
    if k in (*CONTROLS,CUT) and not opt:
        src0=old.OUT if k==CUT else r85.OUT
        ref0=read_json(src0/'results.json')['results'][k][c][tag]
        for field in ('pnl','calmar','calendar_dd','ending'):np.testing.assert_allclose(a[field],ref0[field],rtol=1e-10)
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
        execute([(k,c,tag) for tag in [*CONTEXTS,'slow'] for c in COST for k in ([*CONTROLS,CUT,*CASES] if tag=='fixed' else NAMES)])
if __name__=='__main__':run()
