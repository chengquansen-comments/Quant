"""Independent diagnostic on the V18 execution path, no additional parameter selection."""
from .z3_priorityflip import *
from . import z3_priorityflip as study
from .z3_priorityflip_audit import part,d
TWO=ROOT/'z3-two-coin_20261223'
FIRST=ROOT/'z3-buypriority-r2_20261223'
CHECK=ROOT/'z3-priority-check_20261223'
V=uid(18)
def stricter(bps):
    if not bps:return compile_quotes('normal')
    body=inspect.getsource(base.engine.replay)
    for token,new in [('bars[:,1]<limit','bars[:,1]<limit*(1-buffer)'),('bars[:,2]>limit','bars[:,2]>limit*(1+buffer)')]:
        assert body.count(token)==1
        body=body.replace(token,new)
    fn=FunctionType(compile_quotes.__code__,dict(vars(study),inspect=SimpleNamespace(getsource=lambda _:body)))('normal')
    fn.__globals__['buffer']=bps/10000
    return fn
def run():
    CHECK.mkdir(exist_ok=True)
    proto=read_json(OUT/'protocol.json')
    src=read_json(OUT/'results.json')
    sealed=read_json(TWO/'results.json')
    assert digest(TWO/'plans.json')==sealed['plans']
    inputs=read_json(TWO/'plans.json')
    ds=inputs['dates'];i=ds.index(HYPE);j=len(ds)-1
    assert digest(OUT/'target.json')==src['targets']
    tests=[('normal',0),('dual',0),('b2',2),('b5',5)]
    proto.update(strategy_id='z3-priority-check',variants={V:CASES[V]},controls=[A],scenarios=tests,
        scoring='事后机制反证，不再选优。V18与影子在原同窗三币和虚拟双币比较，冻结原252日倒波动及预算，分腿计算损益差，资金费和交易费另列。另将双边分钟整根穿价加严2与5基点。沿用原固定规模和双成本。V18优于影子仍需独立前瞻。')
    proto['data_visibility'].update(check=digest(Path(__file__)),parents={p0.name:z.pool.shared.old.verified(p0) for p0 in [OUT,TWO,FIRST]})
    jm.write_frozen(CHECK/'protocol.json',proto)
    t=tape();vols=compute(t,ds)
    out={};ledger={}
    for tag,buf in tests:
        sim=stricter(buf)
        sim.__globals__['vols']=vols
        out[tag]={};ledger[tag]={}
        for c in COST:
            a=out[tag][c]={};b=ledger[tag][c]={}
            w,y=map(np.asarray,inputs['plans'][c]['Z3.79-three-20@0.1.0' if tag=='dual' else REF])
            if tag=='dual':assert not np.any(w[:,3])
            for k in [A,V]:
                sim.__globals__['policies']=[k]*len(ds)
                stats,u=sim(t,ds,w,y,x.Z1.FEES[c],REF,seed=SIZE,fixed=True,full=True)
                if tag=='normal':np.testing.assert_allclose(u['nav'],read_json(OUT/'ledger.json')['paths'][k][c]['nav'],rtol=1e-10)
                if tag=='dual':np.testing.assert_allclose(u['nav'][:i+1],ledger['normal'][c][k]['nav'][:i+1],rtol=1e-10)
                b[k]=dict(nav=u['nav'],gross=u['gross'],calendar=u['calendar'])
                m=a[k]={}
                for lab,l,r in [('pre',0,i),('post',i,j),('full',0,j)]:
                    q0=m[lab]=part(u,ds,l,r)
                    amt=np.asarray([[*v[7][:4],v[8],v[9],v[10]] for v in u['ledger'] if ds[l]<v[0]<=ds[r]]).sum(0)
                    assert abs(amt.sum()-q0['pnl'])<1e-5
                    if tag=='dual':assert amt[3]==0.
                    q0['parts']=amt.tolist()
            for lab in ('pre','post','full'):
                cur,ref0=a[V][lab],a[A][lab]
                a[lab]=dict(delta=cur['pnl']-ref0['pnl'],calmar=cur['calmar']-ref0['calmar'],dd=cur['calendar_dd']-ref0['calendar_dd'],parts=(np.array(cur['parts'])-ref0['parts']).tolist())
            print(tag,c,round(a['post']['delta'],2),round(a['full']['delta'],2),flush=True)
    lines=['# V18 分腿归因与成交假设复核 @0.1.0','',V+' 相对 '+A+'。固定 75000 U。normal 原口径，dual 于同期延续 ETH 和 SOL、保留 BTC 轮换并独立重算资本与风险。b2、b5 分别额外要求整分钟穿价 2 和 5 基点。只改变模拟成交条件。','','|检验|成本|阶段|净差U|Calmar差|逐日回撤差|BTC|ETH|SOL|HYPE|V7|资金费|交易费|','|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for tag,s0 in out.items():
        for c,st in s0.items():
            for lab in ['full','pre','post']:
                v=st[lab]
                lines.append(f"|{tag}|{c}|{lab}|{v['delta']:+.2f}|{v['calmar']:+.3f}|{v['dd']:+.3%}|"+'|'.join(f'{n:+.2f}' for n in v['parts'])+'|')
    d.save(CHECK,proto,dict(results=out),dict(dates=ds,paths=ledger),lines)
if __name__=='__main__':run()
