"""New asset transfer: no re-optimization, same dates as the J01 comparison."""
from .z8_jrob_run import *
from . import z8_transfer_inputs as source,z8_jrob_checks as paired,z8_jrob_run as jrun
from datetime import datetime,timezone
from urllib.request import Request,urlopen
import time,hashlib,gzip
from concurrent.futures import ThreadPoolExecutor
from tools.market.jm8_v11 import write_frozen
FAILED=root.with_name('z8-jholdout-input_20261225')
DIR=FAILED.with_name('z8-jholdout-input-r2_20261225')
OUT=root.with_name('z8-jholdout_20261225')
EARLY=root.with_name('z8-jearly_20261225')
paths=[style,j1,primary[3],primary[4]]
assets0=['LLY','GLD','SLV','BNO']
assets1=['VHT','PHYS','GLTR','USL']
versions={k:k.split('@')[0]+'-X1@0.1.0' for k in paths}
sets=[[0],[1],[2],[3],[0,1,2,3]]
oldfiles=[root.parent/'z8-lly128-raw_20261223/LLY.json',root.parent/'z3-brkb-inputs_20261219/GLD.json.gz',root.parent/'z3-brkb-inputs_20261219/SLV.json.gz',root.parent/'z8-bullion-raw_20261223/BNO.json']
def plan():
    return dict(strategy_id='Z8.JX-input-r2',strategy_version='0.1.0',baseline=style,variants=assets1,capital=100000,costs=du.u.COST,windows=[['2015-01-02','2021-10-05'],['2021-10-06','2026-12-10']],parameters=dict(old=assets0,new=assets1,sets=sets,keys=paths),
        execution='仅采集历史日线代理，不实盘。以美国共同交易日比对开盘和复权收盘；原篮子复用冻结收盘与当日开收比。新资产为医疗板块、黄金、贵金属篮子、原油期限代理。相关资产代理不等于可交易同名合约。',
        scoring='研究假设：分散性应在替代资产和更早周期中保留。若更换代理使组合同敞口Calmar及终值多数丧失，或先前各年无正贡献，则不支持外推。代理为预定结构压力检验，不按表现改名单。按原规则逐一和整组替换，长窗核心完全不改，旧期只验证195子策略，过去四个替代品不计新证据。任何共同日期缺口直报。结果均为历史，不作独立前瞻。',
        data_visibility=dict(prior=digest(FAILED/'failed_run.json'),parent={s.name:verified(s)for s in (root,home,source.calendar,du.panel.out)},old={q.name:digest(q) for q in oldfiles},script=digest(Path(__file__))))
def fetch(sym):
    key=DIR/(sym+'.json')
    if key.exists():return key
    if (FAILED/key.name).exists():
        atomic_write(key,(FAILED/key.name).read_bytes())
        return key
    for i in range(4):
        try:
            url=f'https://query{1+i%2}.finance.yahoo.com/v8/finance/chart/{sym}?period1=1356998400&period2=1796947200&interval=1d&events=div%2Csplits'
            with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=15)as v:b=v.read()
            assert json.loads(b)['chart']['result'][0]['meta']['symbol']==sym
            atomic_write(key,b);return key
        except Exception as err:
            if i==3:raise
            time.sleep(1)
def series(sym,path,ds):
    raw=path.read_bytes()
    t=json.loads(gzip.decompress(raw) if raw[:2]==b'\x1f\x8b' else raw)['chart']['result'][0]
    assert t['meta']['symbol']==sym and t['meta']['currency']=='USD'
    index={datetime.fromtimestamp(tm,timezone.utc).date().isoformat():j for j,tm in enumerate(t['timestamp'])}
    ids=[index.get(k,-1)for k in ds]
    assert min(ids)>=0,(sym,[d for d,j in zip(ds,ids)if j<0][:6])
    q=t['indicators']['quote'][0]
    adj=np.asarray(t['indicators']['adjclose'][0]['adjclose'],float)[ids]
    ratio=np.asarray(q['open'],float)[ids]/np.asarray(q['close'],float)[ids]
    assert np.isfinite(adj*ratio).all() and np.min(adj)>0 and np.min(ratio)>0,(sym,[d for d,v in zip(ds,adj*ratio)if not np.isfinite(v)][:6])
    return adj,ratio
def run():
    DIR.mkdir(exist_ok=True)
    freeze(DIR,plan())
    with np.load(source.calendar/'market.npz')as v:days=v['days'][-3500:].tolist()
    assert days[0]=='2013-01-11' and days[-1]=='2026-12-10'
    with ThreadPoolExecutor(4)as pool:files=list(pool.map(fetch,assets1))
    cols=[];op=[];info=[]
    with np.load(du.panel.out/'main.npz')as v:cl=v['px'][:,:4];oo=v['op'][:,:4]
    for j,(sym,file)in enumerate(zip(assets0+assets1,oldfiles+files)):
        v,h=series(sym,file,days)
        if j<4:
            # Use frozen capital returns for existing assets, and a split-neutral open/close ratio.
            v=cl[:,j]
            assert np.isfinite(v).all()
        cols.append(v);op.append(v*h)
        info.append(dict(symbol=sym,days=len(v),source=digest(file)))
        print(sym,len(v),flush=True)
    store(DIR/'prices.npz',days=days,cl=np.stack(cols,1),op=np.stack(op,1),symbols=assets0+assets1)
    rowsave(DIR,'sources.csv',info);finish(DIR,dict(full=3500,forward=0))
    print(verified(DIR))
if __name__=='__main__':run()
