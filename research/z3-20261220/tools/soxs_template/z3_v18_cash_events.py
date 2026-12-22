"""Matched removal of quote changes. Never delete returns or reset inventory."""
from .z3_v18_overlap import *
from . import z3_v18_follow as follow
from .z3_v18_ablate import cohorts
EX=ROOT/'z3-v18-cash-events_20261223'
def selector(key,kind,signal,flat_now,idx,asset,labels0,skip):
    if kind=='first' and (labels0[signal][asset]['birth'],asset) in skip:
        return origin.select(V18,kind,signal,flat_now,idx,asset,labels0,set()) if key in NEW else A
    return follow.select(key,kind,signal,flat_now,idx,asset,labels0,set())
def boot():
    follow.init()
    for engine0 in follow.sims.values():engine0.__globals__['select']=selector
def task(item):
    n,c,tag,remove=item
    key=V18 if n<5 else vid(n)
    _,t=follow.job((key,c,tag,[],remove))
    return item,t['path']['nav']
def run():
    EX.mkdir(exist_ok=True)
    ds,plans=paths()
    info=read_json(origin.ROOT18/'ablation.json')
    tables=[labels(ds,plans[c][0]) for c in COST]
    groups=info['groups']
    assert ds[groups[20][0][0]]=='2024-02-14'
    tests={}
    for n in range(5):
        chosen={}
        for j,g0 in enumerate(groups):
            hit=[(i,a) for i,a in g0 if n>=5 or any(t[i][a] and t[i][a]['birth']==i and classify(t[i][a],20,'restore')==n for t in tables)]
            if hit:chosen[j]=hit
        tests[n]=chosen
    proto=read_json(ROOT18/'protocol.json')
    proto.update(strategy_id='z3-v18-cash-events',scoring='清仓优先事后反证，固定沿用首轮五日合并的起因事件。各类单独把V18等待改为84，保留加仓提速。对22至24分别换回V18。按两档全期现金差均值定正贡献前三组，联合撤销并重放。额外核对第20组2024年2月集中损失。此检验不用于选型。',variants={str(n):('V18 drop '+NAMES0[n] if n<5 else vid(n)) for n in tests})
    proto['data_visibility'].update(test=digest(Path(__file__)),origin=digest(origin.ROOT18/'ablation.json'),recon=z.pool.shared.old.verified(RECON))
    jm.write_frozen(EX/'protocol.json',proto)
    tasks=[(n,c,str(j),hit) for n,chosen in tests.items() for j,hit in chosen.items() for c in COST]
    out={};ledger={}
    i=ds.index(HYPE)
    def pnl(nav):
        cash=SIZE*np.diff(nav)/nav[:-1]
        return np.array([cash[:i].sum(),cash[i:].sum(),cash.sum()])
    def fixed(n,c):
        return pnl((follow.load0(vid(n),c) if n>=5 else origin.load0(V18,c))['path']['nav'])
    paths0=read_json(RECON/"ledger.json")["paths"]
    def control(n,c):
        return pnl(paths0[fnkey(31-(1<<n))][c])
    for n in tests:
        out[n]=dict(base={c:(fixed(n,c)-control(n,c)).tolist() for c in COST},single={},joint={})
    with ProcessPoolExecutor(max_workers=5,initializer=boot) as pool:
        def process(batch):
            print('event tests',len(batch),flush=True)
            for (n,c,tag,_),nav in pool.map(task,batch,chunksize=3):
                v=out[n]
                if tag.isdigit():v['single'].setdefault(int(tag),{})[c]=(fixed(n,c)-pnl(nav)).tolist()
                else:v['joint'].setdefault(tag,{})[c]=(pnl(nav)-control(n,c)).tolist()
                compressed=np.array(nav)-np.array((follow.load0(vid(n),c) if n>=5 else origin.load0(V18,c))['path']['nav'])
                nz=np.flatnonzero(abs(compressed)>1e-8)
                ledger[f'{n}/{c}/{tag}']=[int(nz[0]),compressed[nz[0]:].tolist()] if len(nz) else [len(nav),[]]
        process(tasks)
        more=[]
        for n,v in out.items():
            score=lambda t:sum(v['single'][t][c][-1] for c in COST)/2
            top=v['best']=sorted([j for j in v['single'] if score(j)>1e-5],key=score,reverse=True)[:3]
            for cut in [1,3]:
                for c in COST:more.append((n,c,'top'+str(cut),[p for t in top[:cut] for p in tests[n][t]]))
        process(more)
    # Re-rank separately on each chronological segment by within-segment cash effect.
        segmented=[]
        for n,v in out.items():
            for part0,name in enumerate(['pre','post']):
                quality=lambda j:sum(v['single'][j][c][part0] for c in COST)/2
                pick=sorted([j for j in v['single'] if quality(j)>1e-6 and (groups[j][0][0]<i)==(part0==0)],key=quality,reverse=True)[:3]
                v['top_'+name]=pick
                for c in COST:segmented.append((n,c,name,[p for j in pick for p in tests[n][j]]))
        process(segmented)
    lines=['# 清仓优先分组撤销 @0.1.0','','各类相对在 V18 上仅去掉该类等待的路径。固定 75000 U，分组仅替换报价，其余净值保留。','','|分组|成本|原增量|撤最佳后|撤前三后|去掉2024年2月组后|','|---|---|---|---|---|---|']
    for n,v in out.items():
        for c in COST:
            diff=v['base'][c][-1]
            lines.append(f"|{NAMES0[n] if n<5 else vid(n)}|{c}|{diff:+.2f}|{v['joint']['top1'][c][-1]:+.2f}|{v['joint']['top3'][c][-1]:+.2f}|{diff-v['single'].get(20,{}).get(c,[0])[-1]:+.2f}|")
    d.save(EX,proto,dict(results=out,groups=groups),dict(dates=ds,nav_delta=ledger),lines)
if __name__=='__main__':run()
