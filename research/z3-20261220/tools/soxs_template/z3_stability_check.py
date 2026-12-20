"""Shared adverse-fill and single-asset reversions. No selection."""
from . import z3_stability95 as a,z3_stability99 as b
from .z3_stability99 import *
from itertools import product
CHECK=ROOT/'z3-shadow-stability-check_20261220'
SUBJECTS=CONTROLS+a.CENTERS+b.CENTERS
SYMBOLS=['BTC','ETH','SOL','HYPE']
TESTS=['minlot','buffer2','buffer5',*SYMBOLS]
def init_check():
    global days,plans,data,eng
    days,plans,data=setup();eng={}
    for mod in [a,b]:
        for test in ['minlot','buffer2','buffer5']:
            text=inspect.getsource(mod.compiler)
            if mod is a:
                text=text.replace('dep,tick[j],remain,lot[j])','dep,tick[j],remain,lot[j],False,minimum[j])')
                text=text.replace("    if tag=='thin':", """    if tag.startswith('buffer'):
        buffer=int(tag[-1])/10000
        src=src.replace('bars[:,1]<limit if buy else bars[:,2]>limit',f'bars[:,1]<limit*{1-buffer} if buy else bars[:,2]>limit*{1+buffer}')
    if tag=='thin':""")
            env=dict(vars(mod));exec(text,env)
            eng[mod,test]=env['compiler'](test)
def replay(job):
    k,c,tag=job
    mod=a if k in a.CASES else b
    fn=eng[mod,tag if tag.startswith('buffer') else 'minlot']
    def levels(k,j,*args):
        if tag in SYMBOLS and j==SYMBOLS.index(tag):k=LABEL
        if mod is b:return b.levels(k,j,*args)
        result=a.levels(k,j,*args[:-2])
        if len(result)>1 and min(price*q for price,q in result)<args[-1]:
            cut,flat,lower,anchor,op,buy,depth,tick,rem,lot=args[:-2]
            rate=50 if flat else 25
            result=[(old.quote(('all',rate),j,cut,True,anchor,op,buy,depth,tick),rem)]
        return result
    fn.__globals__.update(levels=levels,rules=[k]*len(days))
    v,l=fn(data,days,*plans[c],x.Z1.FEES[c],OFFICIAL,seed=SIZE,fixed=True)
    return job,{t:v[t] for t in ('pnl','calmar','calendar_dd','cagr')},l['nav']
def run():
    CHECK.mkdir(exist_ok=True)
    proto=read_json(b.OUT/'protocol.json')
    proto.update(strategy_id='z3-shadow-stability-check',variants=SUBJECTS,scenarios=TESTS,
      scoring='事后反证，不参与选优。各币单独用原价，其他保持候选。三档子单名义不足按中心回退。分离测试每分钟必须穿过限价2或5bp才允许成交，报价本身不变。')
    proto['data_visibility'].update(verified=[z.pool.shared.old.verified(r) for r in (a.OUT,b.OUT)],check=digest(Path(__file__)))
    jm.write_frozen(CHECK/'protocol.json',proto)
    rows={k:{c:{} for c in COST} for k in SUBJECTS};paths={k:{c:{} for c in COST} for k in SUBJECTS}
    with ProcessPoolExecutor(max_workers=5,initializer=init_check) as pool:
        for (k,c,tag),v,y in pool.map(replay,product(SUBJECTS,COST,TESTS)):
            rows[k][c][tag]=v;paths[k][c][tag]=y
    lines=['# 执行反证','','单元格为相对同情景原挂法的固定现金净差，单位 U。逐币列为仅该币恢复原挂法。','','|版本|成本|最小名义|穿价2bp|穿价5bp|BTC|ETH|SOL|HYPE|','|---|---|---|---|---|---|---|---|---|']
    for k,t in rows.items():
        for c,v in t.items():
            if k!=a.CENTERS[0]:
                ref=read_json((a if k in a.CASES else b).OUT/'results.json')['results'][k][c]['fixed']
                np.testing.assert_allclose(ref['pnl'],v['minlot']['pnl'],rtol=1e-10)
            lines.append(f'|{k}|{c}|'+''.join(f"{v[j]['pnl']-rows[LABEL][c][j]['pnl']:+.1f}|" for j in TESTS))
    d.save(CHECK,proto,dict(results=rows),paths,lines)
if __name__=='__main__':run()
