"""Z3.V08-V15: urgency based on simulated inventory. No change in daily targets."""
from .z3_shortvol import *
from . import z3_shortvol as previous
OUT=ROOT/'z3-buypriority_20261223'
PAST=ROOT/'z3-shortvol-r2_20261223'
TMP=OUT/'runs'
def uid(n,u=50):return f'Z3.V{n:02d}-u{u}@0.1.0'
CASES={uid(n,u):(n,u) for n in range(8,16) for u in (25,50,75)}
CENTERS=[uid(n) for n in range(8,16)]
NEAR={uid(n):[uid(n,u) for u in (25,75)] for n in range(8,16)}
NAMES=[REF,A,*CENTERS]

def choose(name,j,cut,first,flat,lower,anchor,opening,buy,depth,tick,kind,missing,sigma,trend):
    raw=shadow.quote(shadow.LABEL if name==REF else A,j,cut,0,first,flat,lower,anchor,opening,buy,depth,tick)
    if name in (A,REF) or not buy or sigma<=0:return raw
    typ,u=CASES[name]
    fast=shadow.old.quote(('all',u),j,cut,first,anchor,opening,buy,depth,tick)
    slow=min(raw,base.engine.long_price(anchor,opening,buy,np.clip(sigma*(.1+.004*u),.001,.02),tick))
    if typ==13:
        return shadow.price.quantize(slow+(fast-slow)*missing,tick,True)
    if kind=='first':return fast if typ in (8,10,14,15) else raw
    if typ in (9,10) or (typ in (11,14) and kind=='drift') or (typ==12 and kind=='raise'):return slow
    if typ==15:return shadow.price.quantize(slow+(raw-slow)*trend,tick,True)
    return raw

def compile_quotes(mode):
    src=inspect.getsource(base.engine.replay)
    def replace(needle,value):
        nonlocal src
        assert src.count(needle)==1,needle
        src=src.replace(needle,value)
    replace('    last=0','    last=0\n    classes=[]')
    replace('                remain=abs(r)',"""                name=policies[i]
                prior=weights[max(0,i-lag),j]
                lower=common[j]<prior-1e-12
                category='sell' if not buy else ('first' if abs(qty[j])<lot[j]*.5 else ('raise' if common[j]>prior+1e-12 else 'drift'))
                missing=abs(r)/max(abs(qty[j])+abs(r),lot[j])
                sigma=vols[i,1,j] if t>=4320 else 0.
                strength=0.
                if t>=4320 and buy and name in CASES and CASES[name][0]==15:
                    daily=a[[t-4320,t-2880,t-1440],j,0]
                    ret3=np.diff(np.log(np.r_[daily,anchor[j]]))
                    strength=max(0.,float(ret3.sum()/max(abs(ret3).sum(),1e-12)))
                if full:classes.append([category,missing,i])
                remain=abs(r)""")
    replace('                    limit=long_price(anchor[j],a[begin,j,0],buy,dep,tick[j])',"""                    limit=choose(name,j,reduce[j],begin==submit,flat[j],lower,anchor[j],a[begin,j,0],buy,dep,tick[j],category,missing,sigma,strength)
                    assert limit>0 and (limit<a[begin,j,0] if buy else limit>a[begin,j,0])""")
    replace('    return stats,result','    if full:result["classes"]=classes\n    return stats,result')
    if mode=='thin':replace('    journal=[]','    participation*=.5\n    journal=[]')
    if mode=='slow':
        replace('a[begin+1:end-1,j]','a[begin+6:end-1,j]')
        replace('begin+2+int(h)','begin+7+int(h)')
    env=dict(vars(base),inspect=SimpleNamespace(getsource=lambda _:src))
    fn=FunctionType(base.compile_engine.__code__,env)()
    fn.__globals__.update(A=A,REF=REF,CASES=CASES,choose=choose)
    return fn
def freeze():
    TMP.mkdir(exist_ok=True)
    ds,p0=paths();market=tape();vols=compute(market,ds)
    support={}
    sim=compile_quotes('normal')
    sim.__globals__.update(policies=[A]*len(ds),vols=vols)
    for c,(w,y) in p0.items():
        st,b=sim(market,ds,w,y,x.Z1.FEES[c],REF,seed=SIZE,fixed=True,full=True)
        np.testing.assert_allclose(b['nav'],read_json(PAST/'ledger.json')['paths'][A][c]['nav'],rtol=1e-11)
        buckets={}
        for row,(category,missing,i) in zip(b['orders'],b['classes'],strict=True):
            d,_,j,cut,r,anchor,filled,notional,left,quotes=row
            if r<=0:continue
            for sym in ('all',SYMS[j]):
                name=f"{'post' if d>=HYPE else 'pre'}/{sym}/{category}"
                buckets.setdefault(name,[]).append([i,r*anchor,left*anchor])
        support[c]={k:dict(n=len(v),years=dict(Counter(ds[i][:4] for i,_,_ in v)),requested=sum(m for _,m,_ in v),left=sum(m for _,_,m in v),episodes=sum(j==0 or t[0]-v[j-1][0]>5 for j,t in enumerate(v))) for k,v in buckets.items()}
    proto=read_json(PAST/'protocol.json')
    proto.update(strategy_id='z3-buypriority',baseline=A,variants=CASES,controls=[REF,A],scenarios=TAGS[:-1])
    proto['parameters']=dict(primary=CENTERS,neighbors=NEAR,events=proto['parameters']['events'],support=support,
      rules='日级与提交时钟同上轮，前三个24小时不足时沿用影子。每币按模拟实际库存分组。零库存为首建，已有且日目标权重上调为主动加仓，其余买入为漂移补仓。首建快价从影子买价向时点开价下一跳靠近25/50/75%。慢价用三日振幅均方根除sqrt(4log2)乘20/30/40%，偏离限0.1%到2%，买价不高于影子。两阶段沿用同一分类，按各时点开价作被动约束。V08只首建快，V09仅已有仓慢，V10两者叠加，V11只漂移慢，V12只主动加仓慢，V13按买单量占买后数量的比例从慢价连续向快价靠近，V14首建快且只漂移慢，V15首建快且已有仓按三日正净涨幅除路径总长从慢价向影子价靠近。卖出保持84。只改报价。V08、09、10与84组成交叉实验，其他均为对照。首端及尾端各126/252，前段扣126预热，13段撤销，后段切换对照从84起。')
    proto['data_visibility']=dict(previous={u.name:z.pool.shared.old.verified(u) for u in [round1.OUT,expstudy.OUT,PAST,ROOT/'z3-shortvol-check_20261223']},code=digest(Path(__file__)),audit=digest(Path(__file__).with_name('z3_buypriority_audit.py')),
        inputs={v.relative_to(x.Z1.REPO).as_posix():digest(v) for v in (Path(base.engine.__file__),Path(base.__file__),Path(shadow.__file__),Path(shadow.old.__file__),Path(previous.__file__),RUN/'receipts.json',LAST)})
    for file,h in read_json(RUN/'receipts.json').items():assert sha(RUN/file)==h
    if not (OUT/'protocol.json').exists():jm.write_frozen(OUT/'protocol.json',proto)
    else:assert read_json(OUT/'protocol.json')==json.loads(json.dumps(proto))
    atomic_write(OUT/'target.json',canonical(dict(dates=ds,vols=vols.tolist(),plans={c:[w.tolist(),y.tolist()] for c,(w,y) in p0.items()})))
def init():
    global days,plan,market,vols,sims
    days,plan=paths();market=tape()
    v=read_json(OUT/'target.json');vols=np.array(v['vols'])
    for c,(w,y) in plan.items():
        np.testing.assert_array_equal(w,v['plans'][c][0]);np.testing.assert_array_equal(y,v['plans'][c][1])
    sims={m:compile_quotes(m) for m in ('normal','thin','slow')}
def job(item):
    k,c,tag,*opt=item
    size={'small':50000,'large':100000}.get(tag,SIZE)
    w,v=plan[c]
    rules=[k]*len(days)
    if tag=='postonly':rules[:days.index(HYPE)]=[A]*days.index(HYPE)
    if opt:
        for i,j,t in opt[0]:rules[i:j]=[t]*(j-i)
    fn=sims.get(tag,sims['normal']);fn.__globals__.update(policies=rules,vols=vols)
    stats,b=fn(market,days,w,v,x.Z1.FEES[c],REF,tag='delay' if tag=='delay' else 'normal',seed=size,fixed=tag!='compound',full=tag in ('fixed','postonly'))
    if k in (REF,A) and tag=='fixed':
        root=read_json(round1.OUT/'results.json')['results'][REF][c]['fixed' if k==REF else 'shadow']
        for a0 in ('pnl','calendar_dd','cagr','turn'):np.testing.assert_allclose(stats[a0],root[a0],rtol=1e-10)
    if tag in ('fixed','postonly'):
        orders=b['orders']
        categories={}
        for row,(typ,missing,i) in zip(orders,b['classes'],strict=True):
            day,_,j,cut,r,anchor,filled,notional,left,quotes=row
            assert day==days[i]
            label=('pre' if day<HYPE else 'post')+'/'+typ
            m=categories.setdefault(label,[0.,0.,0.,0.])
            m[0]+=1;m[1]+=abs(r)*anchor;m[2]+=left*anchor;m[3]+=(filled*anchor-notional)*np.sign(r)
        stats['categories']=categories
        delta=np.zeros((len(days)-1,4))
        for day,_,j,cut,r,anchor,filled,notional,left,qs in orders:
            i=days.index(day)
            delta[i,0 if r>0 else 1]+=(filled*anchor-notional)*np.sign(r)
            delta[i,2]+=left*anchor
            delta[i,3]+=abs(r)*anchor
        stats['exec']=delta.tolist()
        offsets=[0]+[i+1 for i,q in enumerate(b['ledger']) if q[0] in days]
        amounts=np.array([[*q[7][:4],q[8],q[9],q[10]] for q in b['ledger']])
        moves=np.diff(np.vstack([np.zeros(7),amounts.cumsum(0)[np.array(offsets[1:])-1]]),axis=0)
        np.testing.assert_allclose(moves.sum(1),SIZE*np.diff(b['nav'])/b['nav'][:-1],atol=1e-6)
        stats['post_amounts']=moves[days.index(HYPE):].sum(0).tolist()
        stats['post_turn']=sum(u[11] for u in b['ledger'][offsets[days.index(HYPE)]:])/SIZE
    return item,dict(stats=stats,path={q:b[q] for q in ('nav','calendar','gross')})
def path(item):return TMP/('-'.join(item[:3])+'.json')
def execute(items):
    todo=[i for i in items if not path(i).exists()]
    print('replays',len(todo),flush=True)
    with ProcessPoolExecutor(max_workers=5,initializer=init) as pool:
        for j,task in enumerate(as_completed([pool.submit(job,i) for i in todo]),1):
            i,v=task.result()
            atomic_write(path(i),canonical(v))
            if not j%20 or j==len(todo):print(j,flush=True)
def run():
    OUT.mkdir(exist_ok=True)
    with catalog_lock(OUT):
        freeze()
        execute([(k,c,t) for t in TAGS if t!='joint' for c in COST for k in ([REF,A,*CASES] if t=='fixed' else NAMES)])
if __name__=='__main__':run()
