"""Sensitivity of a fixed comparison; never choose a quote from the diagnostic."""
from .z3_stability99 import *
from . import z3_stability99 as mod
CHECK2=ROOT/'z3-shadow-blocks_20261220'
SUBJECTS=[LABEL,A,CENTERS[0]]
def start():
    global dates,plans,data,fns
    dates,plans,data=setup()
    fns={}
    for lag in [0,1,15]:
        code=inspect.getsource(mod.compiler).replace('a[begin+1:end-1,j]',f'a[begin+{lag}:end-1,j]').replace('begin+2+int(h)',f'begin+{lag+1}+int(h)')
        env=dict(vars(mod));exec(code,env)
        fns[lag]=env['compiler']('fixed')
def calc(t):
    k,c,lag,seed=t
    fn=fns[lag]
    fn.__globals__['rules']=[k]*len(dates)
    a,b=fn(data,dates,*plans[c],x.Z1.FEES[c],OFFICIAL,seed=seed,fixed=True)
    vals={n:a[n] for n in ('calmar','cagr','calendar_dd','pnl')}
    vals['cover']=a['exit']['coverage']
    return t,vals,b['nav']
def run():
    from itertools import product
    CHECK2.mkdir(exist_ok=True)
    pr=read_json(OUT/'protocol.json')
    pr.update(strategy_id='z3-shadow-blocks',scoring='补充反证，不选参。只检验原价、84与99-half-50。整阶段前0、1、15分钟无成交，0代表首分钟可穿价，属于偏乐观情景；5、7.5、10万。按连续21、63、126收益循环分块配对重抽1万次，种子9501，累计现金差百分位区间，不包含择优校正。')
    pr['data_visibility'].update(source=z.pool.shared.old.verified(OUT),code_check=digest(Path(__file__)))
    jm.write_frozen(CHECK2/'protocol.json',pr)
    stats={};paths={}
    with ProcessPoolExecutor(max_workers=5,initializer=start) as pool:
        for (k,c,t,seed),a,b in pool.map(calc,product(SUBJECTS,COST,[0,1,15],[50000,75000,100000])):
            name=f'{seed}-{c}-{t}'
            stats.setdefault(name,{})[k]=a
            paths.setdefault(name,{})[k]=b
    full=read_json(OUT/'ledger.json')
    lines=['# 执行时间敏感性与重抽','','仅作事后反证，首分钟可成交为乐观情景。','','|本金-成本-跳过分钟|版本|净现金U|年化|回撤|共同Calmar|减仓覆盖|','|---|---|---|---|---|---|---|']
    for name,v in stats.items():
        for k,a in v.items():lines.append(f"|{name}|{k}|{a['pnl']:.2f}|{a['cagr']:.2%}|{a['calendar_dd']:.2%}|{a['calmar']:.3f}|{a['cover']:.2%}|")
    diag={}
    for c in COST:
        q=paths['75000-'+c+'-1']
        for k in SUBJECTS:np.testing.assert_array_equal(full['paths'][k][c]['nav'],q[k])
        diag[c]={}
        for k,ctrl in [(A,LABEL),(CENTERS[0],A),(CENTERS[0],LABEL)]:
            delta=(np.diff(q[k])/q[k][:-1]-np.diff(q[ctrl])/q[ctrl][:-1])*SIZE
            n=len(delta)
            rows=diag[c][k+' vs '+ctrl]={}
            for length in (21,63,126):
                rng=np.random.default_rng(9501)
                starts=rng.integers(0,n,(10000,(n+length-1)//length))
                prefix=np.r_[0,np.cumsum(np.tile(delta,2))]
                ends=starts+length
                ends[:,-1]-=starts.shape[1]*length-n
                total=(prefix[ends]-prefix[starts]).sum(1)
                rows[length]=dict(interval=np.quantile(total,[.025,.975]).tolist(),positive=float((total>0).mean()))
    d.save(CHECK2,pr,dict(results=stats,bootstrap=diag),paths,lines)
if __name__=='__main__':run()
